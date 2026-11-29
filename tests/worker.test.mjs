// Tests for worker/index.js, the docs Worker that serves the aae-site R2 bucket
// under /media/. Both bindings are stand-ins; nothing here reaches Cloudflare.
//
// Run: node --test tests/*.test.mjs
//
// Assumption the stand-in makes about R2 and the tests pin: the Worker computes
// every byte range itself from the object's size (a head call) and passes
// get() a range that is inside the object. The stand-in throws on a range
// outside the object, so a Worker that relied on R2's own handling of an
// unsatisfiable range fails here. How the real binding answers that case is not
// verified.

import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const WORKER = `${ROOT}worker/index.js`;
const KEYS = `${ROOT}worker/key.js`;

const TAG = 'alpha-20261129-085748-b5560a7';
const KEY = `media/marvel/${TAG}/e1.mp4`;
const URL_OF = (path) => `https://docs.darkatelier.org${path}`;
const BYTES = Uint8Array.from({ length: 500 }, (_, i) => i % 251);
const ETAG = '"abc123"';
const UPLOADED = new Date('2026-11-29T08:57:48Z');

async function loadWorker() {
  assert.ok(existsSync(WORKER), 'worker/index.js must exist');
  const mod = await import(pathToFileURL(WORKER).href);
  assert.equal(typeof mod.default?.fetch, 'function', 'worker/index.js must export default { fetch }');
  return mod.default;
}

// A bucket holding one object. Records every method the Worker touches, and
// throws on the ones it must never call.
function makeBucket(objects = { [KEY]: { bytes: BYTES, contentType: 'video/mp4' } }) {
  const calls = [];
  const meta = (key, extra = {}) => {
    const o = objects[key];
    return {
      key,
      size: o.bytes.length,
      httpEtag: ETAG,
      uploaded: UPLOADED,
      httpMetadata: { contentType: o.contentType },
      writeHttpMetadata(headers) {
        headers.set('content-type', o.contentType);
      },
      ...extra,
    };
  };
  const bucket = {
    calls,
    async head(key) {
      calls.push({ method: 'head', key });
      return key in objects ? meta(key) : null;
    },
    async get(key, options = {}) {
      calls.push({ method: 'get', key, options });
      if (!(key in objects)) return null;
      const o = objects[key];
      const range = options.range;
      if (range) {
        assert.ok(
          Number.isInteger(range.offset) && Number.isInteger(range.length) &&
            range.offset >= 0 && range.length > 0 && range.offset + range.length <= o.bytes.length,
          `get() was given a range outside the object: ${JSON.stringify(range)}`,
        );
      }
      const failed = failsPrecondition(options.onlyIf);
      if (failed) return meta(key); // an object with no body, as R2 returns it
      const slice = range ? o.bytes.slice(range.offset, range.offset + range.length) : o.bytes;
      return meta(key, {
        body: new Response(slice).body,
        range: range ?? { offset: 0, length: o.bytes.length },
      });
    },
  };
  for (const name of ['put', 'delete', 'list', 'createMultipartUpload', 'resumeMultipartUpload']) {
    bucket[name] = async (...args) => {
      calls.push({ method: name, args });
      throw new Error(`the Worker must never call ${name}`);
    };
  }
  return bucket;
}

function failsPrecondition(headers) {
  if (!headers) return false;
  const get = (n) => headers.get(n);
  if (get('if-match') !== null && get('if-match') !== ETAG) return true;
  if (get('if-none-match') !== null && get('if-none-match') === ETAG) return true;
  if (get('if-unmodified-since') !== null && UPLOADED > new Date(get('if-unmodified-since'))) return true;
  if (get('if-modified-since') !== null && UPLOADED <= new Date(get('if-modified-since'))) return true;
  return false;
}

function makeEnv(bucket = makeBucket()) {
  const assetRequests = [];
  return {
    bucket,
    assetRequests,
    env: {
      MEDIA: bucket,
      ASSETS: {
        async fetch(request) {
          assetRequests.push(request);
          return new Response('asset', { status: 200, headers: { 'x-from': 'assets' } });
        },
      },
    },
  };
}

async function call(path, { method = 'GET', headers = {}, bucket } = {}) {
  const worker = await loadWorker();
  const { env, bucket: b, assetRequests } = makeEnv(bucket);
  const request = new Request(URL_OF(path), { method, headers });
  const response = await worker.fetch(request, env, {});
  return { response, bucket: b, assetRequests, request };
}

const bodyOf = async (response) => new Uint8Array(await response.arrayBuffer());

test('a path outside /media/ goes to the assets binding, unchanged, and never to the bucket', async () => {
  for (const path of ['/', '/e1-tour/', '/reference/marvel_get/', '/media', '/mediax/y', '/404.html']) {
    const { response, bucket, assetRequests, request } = await call(path);
    assert.equal(response.headers.get('x-from'), 'assets', path);
    assert.equal(assetRequests.length, 1, path);
    assert.equal(assetRequests[0], request, `${path}: the same request must reach ASSETS`);
    assert.deepEqual(bucket.calls, [], `${path}: the bucket must not be touched`);
  }
});

test('a non-media path keeps its method, so a page POST is the assets binding\'s to refuse', async () => {
  const { response, assetRequests } = await call('/e1-tour/', { method: 'POST' });
  assert.equal(assetRequests.length, 1);
  assert.equal(assetRequests[0].method, 'POST');
  assert.equal(response.headers.get('x-from'), 'assets');
});

test('under /media/ only GET and HEAD are accepted; the rest get 405 with Allow', async () => {
  for (const method of ['POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS']) {
    const { response, bucket, assetRequests } = await call(`/${KEY}`, { method });
    assert.equal(response.status, 405, method);
    assert.equal(response.headers.get('allow'), 'GET, HEAD', method);
    assert.deepEqual(bucket.calls, [], `${method}: the bucket must not be touched`);
    assert.equal(assetRequests.length, 0, method);
  }
});

test('a path that breaks the key rule is 404 and never reaches the bucket', async () => {
  const bad = [
    '/media/',
    '/media/..%2fsecret',
    '/media/marvel/..%2f..%2fx',
    '/media/%2e%2e%2fsecret',
    '/media/a%2fb',
    '/media/a%00b',
    '/media/a b',
    '/media/a;b',
    '/media/a:b',
    '/media/caf%C3%A9',
  ];
  for (const path of bad) {
    const { response, bucket } = await call(path);
    assert.equal(response.status, 404, path);
    assert.deepEqual(bucket.calls, [], `${path}: the bucket must not be touched`);
  }
});

test('a dot segment is folded out by the URL parser, so it reaches the assets binding and never the bucket', async () => {
  // new Request() turns these into /secret and /x before the Worker runs, so
  // the Worker sees no /media/ path and must hand them on unchanged.
  for (const path of ['/media/%2e%2e/secret', '/media/marvel/%2e%2e/%2e%2e/x', '/media/../secret']) {
    const { response, bucket, assetRequests, request } = await call(path);
    assert.equal(new URL(request.url).pathname.startsWith('/media/'), false, `${path}: the parser must fold it out of /media/`);
    assert.equal(response.headers.get('x-from'), 'assets', path);
    assert.equal(assetRequests.length, 1, path);
    assert.deepEqual(bucket.calls, [], `${path}: the bucket must not be touched`);
  }
});

test('a key with an empty segment is 404 and never reaches the bucket', async () => {
  for (const path of ['/media//x', '/media/marvel//e1.mp4', '/media/marvel/t/', '/media/a/./']) {
    const { response, bucket } = await call(path);
    assert.equal(response.status, 404, path);
    assert.deepEqual(bucket.calls, [], `${path}: the bucket must not be touched`);
  }
});

const segmentsOf = (key) => key.split('/');
const isDotSegment = (segment) => segment === '.' || segment === '..';

// The URL parser folds a literal dot segment out of the path before the Worker
// runs, so these paths may be served as the folded key, or reach assets. What the
// test pins is that no key with a "." segment ever reaches the bucket.
test('a key with a "." segment never reaches the bucket', async () => {
  for (const path of ['/media/./x', '/media/a/./b', '/media/marvel/./t/./e1.mp4']) {
    const { bucket } = await call(path);
    for (const c of bucket.calls) {
      assert.ok(!segmentsOf(c.key).includes('.'), `${path}: the bucket was asked for ${c.key}`);
    }
  }
});

test('a key with a ".." segment never reaches the bucket', async () => {
  for (const path of ['/media/a/../b', '/media/../x', '/media/a/b/../../c']) {
    const { bucket } = await call(path);
    for (const c of bucket.calls) {
      assert.ok(!segmentsOf(c.key).some(isDotSegment), `${path}: the bucket was asked for ${c.key}`);
    }
  }
});

// keyFor(rawPath) is the key rule on its own: it takes a raw path, with no URL
// parsing in front of it, and returns the bucket key or null for a path it refuses.
async function keyFor() {
  assert.ok(existsSync(KEYS), 'worker/key.js must exist');
  const mod = await import(pathToFileURL(KEYS).href);
  assert.equal(typeof mod.keyFor, 'function', 'worker/key.js must export keyFor(rawPath)');
  return mod.keyFor;
}

test('keyFor returns the key of a good media path', async () => {
  const f = await keyFor();
  assert.equal(f(`/${KEY}`), KEY);
  assert.equal(f('/media/a.b_c-d/e.txt'), 'media/a.b_c-d/e.txt');
});

test('keyFor refuses a raw path with a "." segment', async () => {
  const f = await keyFor();
  for (const path of ['/media/./x', '/media/a/./b', '/media/marvel/./t/e1.mp4']) {
    assert.equal(f(path), null, path);
  }
});

test('keyFor refuses a raw path with a ".." segment', async () => {
  const f = await keyFor();
  for (const path of ['/media/../x', '/media/marvel/../x', '/media/a/b/../../c']) {
    assert.equal(f(path), null, path);
  }
});

test('keyFor refuses an empty segment and every path outside the rule', async () => {
  const f = await keyFor();
  for (const path of ['/media//x', '/media/a//b', '/media/a/', '/media/', '/x', '/media', '/media/a%2fb', '/media/a b']) {
    assert.equal(f(path), null, path);
  }
});

test('the key is the path without its leading slash, and the query string is not part of it', async () => {
  const { response, bucket } = await call(`/${KEY}?download=1`);
  assert.equal(response.status, 200);
  assert.deepEqual(bucket.calls.map((c) => [c.method, c.key]), [['get', KEY]]);
});

test('a missing object is 404', async () => {
  const { response, bucket } = await call('/media/marvel/nope/e1.mp4');
  assert.equal(response.status, 404);
  assert.ok(bucket.calls.length > 0, 'the bucket must be asked');
  assert.ok(bucket.calls.every((c) => c.key === 'media/marvel/nope/e1.mp4'));
});

test('GET returns the object with its stored type and the fixed headers', async () => {
  const { response } = await call(`/${KEY}`);
  assert.equal(response.status, 200);
  assert.deepEqual(await bodyOf(response), BYTES);
  assert.equal(response.headers.get('content-type'), 'video/mp4');
  assert.equal(response.headers.get('etag'), ETAG);
  assert.equal(response.headers.get('accept-ranges'), 'bytes');
  assert.equal(response.headers.get('x-content-type-options'), 'nosniff');
  const cache = response.headers.get('cache-control') ?? '';
  assert.match(cache, /\bimmutable\b/);
  assert.match(cache, /\bmax-age=\d+/);
});

test('HEAD answers from head(): the headers and the length, no body, no get', async () => {
  const { response, bucket } = await call(`/${KEY}`, { method: 'HEAD' });
  assert.equal(response.status, 200);
  assert.equal((await response.arrayBuffer()).byteLength, 0);
  assert.equal(response.headers.get('content-type'), 'video/mp4');
  assert.equal(response.headers.get('etag'), ETAG);
  assert.equal(response.headers.get('accept-ranges'), 'bytes');
  assert.equal(response.headers.get('content-length'), String(BYTES.length));
  assert.deepEqual(bucket.calls.map((c) => c.method), ['head']);
});

test('HEAD of a missing object is 404', async () => {
  const { response } = await call('/media/marvel/nope/e1.mp4', { method: 'HEAD' });
  assert.equal(response.status, 404);
});

test('get() receives the request headers as onlyIf', async () => {
  const { bucket, request } = await call(`/${KEY}`, { headers: { 'if-none-match': '"other"' } });
  const get = bucket.calls.find((c) => c.method === 'get');
  assert.ok(get, 'a GET must call get()');
  assert.ok(get.options.onlyIf, 'get() must be given onlyIf');
  assert.equal(get.options.onlyIf.get('if-none-match'), request.headers.get('if-none-match'));
});

test('a condition that holds still returns the object', async () => {
  const { response } = await call(`/${KEY}`, { headers: { 'if-none-match': '"other"' } });
  assert.equal(response.status, 200);
  assert.deepEqual(await bodyOf(response), BYTES);
});

test('If-None-Match and If-Modified-Since that match give 304 with no body and the validators', async () => {
  const cases = [
    { 'if-none-match': ETAG },
    { 'if-modified-since': UPLOADED.toUTCString() },
  ];
  for (const headers of cases) {
    const { response } = await call(`/${KEY}`, { headers });
    assert.equal(response.status, 304, JSON.stringify(headers));
    assert.equal((await response.arrayBuffer()).byteLength, 0);
    assert.equal(response.headers.get('etag'), ETAG);
    assert.match(response.headers.get('cache-control') ?? '', /\bimmutable\b/);
  }
});

test('If-Match and If-Unmodified-Since that fail give 412 with no body', async () => {
  const cases = [
    { 'if-match': '"other"' },
    { 'if-unmodified-since': new Date(UPLOADED.getTime() - 86400000).toUTCString() },
  ];
  for (const headers of cases) {
    const { response } = await call(`/${KEY}`, { headers });
    assert.equal(response.status, 412, JSON.stringify(headers));
    assert.equal((await response.arrayBuffer()).byteLength, 0);
  }
});

test('a weak If-Match never matches, so it gives 412 and not 304', async () => {
  // If-Match uses strong comparison (RFC 9110 13.1.1): a weak tag fails even when
  // its opaque part equals the stored one.
  for (const headers of [{ 'if-match': `W/${ETAG}` }, { 'if-match': `W/${ETAG}, W/"other"` }]) {
    const { response } = await call(`/${KEY}`, { headers });
    assert.equal(response.status, 412, JSON.stringify(headers));
    assert.equal((await response.arrayBuffer()).byteLength, 0);
  }
});

test('a failed precondition is answered before a range that cannot be satisfied', async () => {
  // RFC 9110 13.2.2 evaluates preconditions before Range, so 304 and 412 win over 416.
  const cases = [
    [{ 'if-none-match': ETAG, range: 'bytes=9999-' }, 304],
    [{ 'if-match': '"other"', range: 'bytes=9999-' }, 412],
  ];
  for (const [headers, status] of cases) {
    const { response } = await call(`/${KEY}`, { headers });
    assert.equal(response.status, status, JSON.stringify(headers));
    assert.equal((await response.arrayBuffer()).byteLength, 0);
  }
});

test('a single byte range gives 206 with Content-Range and the right length', async () => {
  const cases = [
    ['bytes=0-99', 0, 99],
    ['bytes=100-199', 100, 199],
    ['bytes=-50', 450, 499],
    ['bytes=400-', 400, 499],
    ['bytes=400-9999', 400, 499],
    ['bytes=7-7', 7, 7],
  ];
  for (const [range, first, last] of cases) {
    const { response, bucket } = await call(`/${KEY}`, { headers: { range } });
    assert.equal(response.status, 206, range);
    assert.equal(response.headers.get('content-range'), `bytes ${first}-${last}/${BYTES.length}`, range);
    assert.equal(response.headers.get('content-length'), String(last - first + 1), range);
    assert.equal(response.headers.get('accept-ranges'), 'bytes', range);
    assert.equal(response.headers.get('etag'), ETAG, range);
    assert.deepEqual(await bodyOf(response), BYTES.slice(first, last + 1), range);
    const get = bucket.calls.find((c) => c.method === 'get');
    assert.deepEqual(get.options.range, { offset: first, length: last - first + 1 }, range);
  }
});

test('a range that cannot be satisfied gives 416 with Content-Range bytes */size and reads no body', async () => {
  for (const range of ['bytes=500-600', 'bytes=9999-', 'bytes=-0']) {
    const { response, bucket } = await call(`/${KEY}`, { headers: { range } });
    assert.equal(response.status, 416, range);
    assert.equal(response.headers.get('content-range'), `bytes */${BYTES.length}`, range);
    assert.ok(!bucket.calls.some((c) => c.method === 'get' && c.options.range), `${range}: no get with a range`);
  }
});

test('a range the Worker does not honor is ignored and the whole object is returned', async () => {
  for (const range of ['bytes=0-1,5-6', 'bytes=abc', 'items=0-5', 'bytes=9-3']) {
    const { response } = await call(`/${KEY}`, { headers: { range } });
    assert.equal(response.status, 200, range);
    assert.deepEqual(await bodyOf(response), BYTES, range);
  }
});

test('a range on a missing object is 404', async () => {
  const { response } = await call('/media/marvel/nope/e1.mp4', { headers: { range: 'bytes=0-9' } });
  assert.equal(response.status, 404);
});

test('across every case the Worker calls only get and head', async () => {
  const paths = [`/${KEY}`, '/media/marvel/nope/e1.mp4', '/media/', '/e1-tour/'];
  const calls = [];
  for (const path of paths) {
    for (const method of ['GET', 'HEAD', 'POST', 'DELETE']) {
      const { bucket } = await call(path, { method, headers: { range: 'bytes=0-9' } });
      calls.push(...bucket.calls);
    }
  }
  assert.ok(calls.length > 0, 'the cases must reach the bucket');
  assert.deepEqual([...new Set(calls.map((c) => c.method))].sort(), ['get', 'head']);
});

test('the source names no write or list call on the bucket', () => {
  assert.ok(existsSync(WORKER), 'worker/index.js must exist');
  const source = readFileSync(WORKER, 'utf8');
  assert.ok(source.trim().length > 0, 'worker/index.js must not be empty');
  // Only the bucket binding is named, so headers.delete() and the like are not caught.
  for (const name of ['put', 'delete', 'list', 'createMultipartUpload', 'resumeMultipartUpload']) {
    assert.doesNotMatch(source, new RegExp(`\\bMEDIA\\s*\\.\\s*${name}\\s*\\(`), `the source must not call MEDIA.${name}(`);
  }
  assert.match(source, /\.get\(/, 'the source must read with get');
});

test('the Worker text has no em dash', () => {
  assert.ok(existsSync(WORKER), 'worker/index.js must exist');
  const source = readFileSync(WORKER, 'utf8');
  assert.ok(source.trim().length > 0, 'worker/index.js must not be empty');
  assert.ok(!source.includes('\u2014'), 'no em dash');
});
