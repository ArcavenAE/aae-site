// Tests for the deploy configuration of the docs Worker: wrangler.jsonc, the
// bucket check that runs before the deploy, and the workflow that wires them.
// Nothing here reaches Cloudflare or GitHub.
//
// Run: node --test tests/*.test.mjs

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const WRANGLER = join(ROOT, 'wrangler.jsonc');
const CHECK = join(ROOT, 'scripts', 'check-r2-bucket.mjs');
const SITE_YML = join(ROOT, '.github', 'workflows', 'site.yml');

// JSONC: drop // and /* */ comments outside strings, then parse.
function parseJsonc(text) {
  let out = '';
  let inString = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const next = text[i + 1];
    if (inString) {
      out += c;
      if (c === '\\') out += text[++i];
      else if (c === '"') inString = false;
    } else if (c === '"') {
      inString = true;
      out += c;
    } else if (c === '/' && next === '/') {
      while (i < text.length && text[i] !== '\n') i++;
      out += '\n';
    } else if (c === '/' && next === '*') {
      i = text.indexOf('*/', i + 2) + 1;
    } else {
      out += c;
    }
  }
  return JSON.parse(out.replace(/,(\s*[}\]])/g, '$1'));
}

const wrangler = () => parseJsonc(readFileSync(WRANGLER, 'utf8'));

test('wrangler.jsonc is assets plus a script, with the ASSETS and MEDIA bindings', () => {
  const config = wrangler();
  assert.equal(config.main, 'worker/index.js');
  assert.equal(config.assets.directory, './dist');
  assert.equal(config.assets.binding, 'ASSETS');
  assert.equal(config.assets.not_found_handling, '404-page');
  assert.deepEqual(config.assets.run_worker_first, ['/media/*']);
  assert.deepEqual(config.r2_buckets, [{ binding: 'MEDIA', bucket_name: 'aae-site' }]);
  // What the assets-only deploy already set stays.
  assert.equal(config.name, 'aae-site');
  assert.deepEqual(config.routes, [{ pattern: 'docs.darkatelier.org', custom_domain: true }]);
  assert.equal(config.workers_dev, false);
  assert.equal(config.send_metrics, false);
});

test('the Worker file that main names exists', () => {
  const { main } = wrangler();
  assert.equal(typeof main, 'string', 'wrangler.jsonc must name a main script');
  assert.ok(existsSync(join(ROOT, main)), `${main} must exist`);
});

// The bucket check: node scripts/check-r2-bucket.mjs <wrangler.jsonc>, with the
// variable R2_BUCKET in its environment. It exits 0 only when the MEDIA binding
// names that bucket.
function runCheck(config, env) {
  assert.ok(existsSync(CHECK), 'scripts/check-r2-bucket.mjs must exist');
  const dir = mkdtempSync(join(tmpdir(), 'r2check-'));
  const file = join(dir, 'wrangler.jsonc');
  writeFileSync(file, config);
  return spawnSync(process.execPath, [CHECK, file], {
    env: { PATH: process.env.PATH, HOME: dir, ...env },
    encoding: 'utf8',
    timeout: 20000,
  });
}

const CONFIG = (bucket) => `{
  // a comment, with "quotes" and a // inside it
  "name": "aae-site",
  "r2_buckets": [{ "binding": "MEDIA", "bucket_name": "${bucket}" }],
}`;

test('the bucket check passes when the binding names the variable\'s bucket', () => {
  const r = runCheck(CONFIG('aae-site'), { R2_BUCKET: 'aae-site' });
  assert.equal(r.status, 0, r.stderr);
});

test('the bucket check fails on a difference and names both buckets', () => {
  const r = runCheck(CONFIG('aae-site'), { R2_BUCKET: 'other-bucket' });
  assert.equal(r.status, 1, 'a difference must exit 1');
  assert.match(r.stderr, /aae-site/);
  assert.match(r.stderr, /other-bucket/);
});

test('the bucket check fails when R2_BUCKET is unset or empty', () => {
  for (const env of [{}, { R2_BUCKET: '' }]) {
    const r = runCheck(CONFIG('aae-site'), env);
    assert.equal(r.status, 1, JSON.stringify(env));
    assert.match(r.stderr, /R2_BUCKET/);
  }
});

test('the bucket check fails when there is no MEDIA binding', () => {
  const none = runCheck('{ "name": "aae-site" }', { R2_BUCKET: 'aae-site' });
  assert.equal(none.status, 1);
  assert.match(none.stderr, /MEDIA/);
  const other = runCheck(
    '{ "r2_buckets": [{ "binding": "OTHER", "bucket_name": "aae-site" }] }',
    { R2_BUCKET: 'aae-site' },
  );
  assert.equal(other.status, 1);
  assert.match(other.stderr, /MEDIA/);
});

test('the bucket check passes on the committed wrangler.jsonc with the bucket it names', () => {
  assert.ok(existsSync(CHECK), 'scripts/check-r2-bucket.mjs must exist');
  const r = spawnSync(process.execPath, [CHECK, WRANGLER], {
    env: { PATH: process.env.PATH, R2_BUCKET: 'aae-site' },
    encoding: 'utf8',
    timeout: 20000,
  });
  assert.equal(r.status, 0, r.stderr);
});

const yml = () => readFileSync(SITE_YML, 'utf8');
const jobs = () => {
  const text = yml();
  const at = text.indexOf('\n  deploy:\n');
  assert.ok(at > 0, 'site.yml must have a deploy job');
  return { build: text.slice(0, at), deploy: text.slice(at) };
};

test('the link check excludes /media/ and no longer carries the narrower media exclude', () => {
  const { build } = jobs();
  assert.ok(build.includes("--exclude '/media/'"), "the link check must exclude '/media/'");
  assert.ok(!build.includes("--exclude '/media/marvel/'"), 'the narrower exclude is replaced');
});

test('the deploy job checks the bucket before wrangler runs, with R2_BUCKET from the repository variable', () => {
  const { deploy } = jobs();
  const check = deploy.indexOf('scripts/check-r2-bucket.mjs');
  const wranglerAction = deploy.indexOf('cloudflare/wrangler-action');
  assert.ok(check > 0, 'the deploy job must run scripts/check-r2-bucket.mjs');
  assert.ok(wranglerAction > check, 'the check must come before the wrangler step');
  assert.ok(deploy.slice(0, wranglerAction).includes('R2_BUCKET: ${{ vars.R2_BUCKET }}'),
    'the check step must read R2_BUCKET from vars.R2_BUCKET');
});

test('the check runs after Node is set up in the deploy job', () => {
  const { deploy } = jobs();
  const setup = deploy.indexOf('actions/setup-node');
  assert.ok(setup > 0, 'the deploy job sets up Node');
  assert.ok(deploy.indexOf('scripts/check-r2-bucket.mjs') > setup, 'the check needs node on PATH');
});

test('the build job runs node --test after Node is set up', () => {
  const { build } = jobs();
  const setup = build.indexOf('actions/setup-node');
  const run = build.indexOf('node --test');
  assert.ok(run > 0, 'the build job must run node --test');
  assert.ok(run > setup, 'node --test must come after setup-node');
});
