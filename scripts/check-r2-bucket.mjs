// Fails unless the MEDIA binding in a wrangler.jsonc names the bucket in the
// environment variable R2_BUCKET. The deploy job runs it before wrangler, so a
// Worker never binds a bucket other than the one the repository variable names.
//
// Usage: R2_BUCKET=<bucket> node scripts/check-r2-bucket.mjs <wrangler.jsonc>

import { readFileSync } from 'node:fs';

// JSONC: drop // and /* */ comments outside strings and trailing commas, then parse.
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

function fail(message, code = 1) {
  console.error(`check-r2-bucket: ${message}`);
  process.exit(code);
}

const file = process.argv[2];
if (!file) fail('usage: check-r2-bucket.mjs <wrangler.jsonc>', 2);

const expected = process.env.R2_BUCKET ?? '';
if (expected === '') fail('R2_BUCKET is not set');

let config;
try {
  config = parseJsonc(readFileSync(file, 'utf8'));
} catch (error) {
  fail(`cannot read ${file}: ${error.message}`);
}

const binding = (config.r2_buckets ?? []).find((b) => b.binding === 'MEDIA');
if (!binding) fail(`no r2_buckets binding named MEDIA in ${file}`);
if (binding.bucket_name !== expected) {
  fail(`bucket_name '${binding.bucket_name}' in ${file} does not match R2_BUCKET '${expected}'`);
}
console.log(`check-r2-bucket: MEDIA binds '${expected}'`);
