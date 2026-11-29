// The docs Worker. Pages are static assets; this script adds one read-only
// route, /media/*, that serves the aae-site R2 bucket through the MEDIA binding.
// Nothing under media/ is private. The binding can also write, list and
// delete; this file calls get and head only.

const KEY_RULE = /^media\/[A-Za-z0-9._/-]+$/;

// The key rule alone. Takes a raw request path, as the URL parser leaves it, and
// returns the bucket key, or null for a path the Worker refuses. A percent escape
// is never decoded, so it cannot spell a character the rule refuses. A key with
// an empty, "." or ".." segment is refused as well; the parser folds literal dot
// segments before the Worker runs, and this does not rely on that.
export function keyFor(rawPath) {
  const key = rawPath.startsWith('/') ? rawPath.slice(1) : rawPath;
  if (!KEY_RULE.test(key)) return null;
  const refused = key.split('/').some((segment) => segment === '' || segment === '.' || segment === '..');
  return refused ? null : key;
}

// Keys carry the release tag and are written once, so a stored object does not change.
const CACHE_CONTROL = 'public, max-age=31536000, immutable';

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (!pathname.startsWith('/media/')) return env.ASSETS.fetch(request);

    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return new Response('Method Not Allowed', { status: 405, headers: { allow: 'GET, HEAD' } });
    }

    const key = keyFor(pathname);
    if (key === null) return notFound();

    return request.method === 'HEAD' ? head(request, env, key) : get(request, env, key);
  },
};

function notFound() {
  return new Response('Not Found', { status: 404 });
}

async function head(request, env, key) {
  const object = await env.MEDIA.head(key);
  if (!object) return notFound();
  const status = failedCondition(request.headers, object);
  if (status) return new Response(null, { status, headers: metadata(object) });
  const headers = metadata(object);
  headers.set('content-length', String(object.size));
  return new Response(null, { status: 200, headers });
}

async function get(request, env, key) {
  const options = { onlyIf: request.headers };
  let range = null;

  const header = request.headers.get('range');
  if (header !== null) {
    // The size comes from head, so get is only ever given a range inside the object.
    const stat = await env.MEDIA.head(key);
    if (!stat) return notFound();
    const parsed = parseRange(header, stat.size);
    if (parsed === 'unsatisfiable') {
      return new Response(null, { status: 416, headers: { 'content-range': `bytes */${stat.size}` } });
    }
    if (parsed) {
      range = parsed;
      options.range = { offset: range.first, length: range.last - range.first + 1 };
    }
  }

  const object = await env.MEDIA.get(key, options);
  if (!object) return notFound();

  const headers = metadata(object);
  if (!object.body) {
    // A condition failed and R2 returned the object without its body.
    return new Response(null, { status: failedCondition(request.headers, object) ?? 304, headers });
  }

  if (range) {
    headers.set('content-range', `bytes ${range.first}-${range.last}/${object.size}`);
    headers.set('content-length', String(range.last - range.first + 1));
    return new Response(object.body, { status: 206, headers });
  }
  headers.set('content-length', String(object.size));
  return new Response(object.body, { status: 200, headers });
}

function metadata(object) {
  const headers = new Headers();
  object.writeHttpMetadata(headers);
  headers.set('etag', object.httpEtag);
  headers.set('last-modified', object.uploaded.toUTCString());
  headers.set('accept-ranges', 'bytes');
  headers.set('cache-control', CACHE_CONTROL);
  headers.set('x-content-type-options', 'nosniff');
  return headers;
}

// One range, "bytes=first-last", "bytes=first-" or "bytes=-count". Anything else
// (several ranges, another unit, a bad number) is ignored and the whole object is
// sent, which the standard allows. Returns { first, last }, 'unsatisfiable' or null.
function parseRange(header, size) {
  const match = /^bytes=(\d*)-(\d*)$/.exec(header.trim());
  if (!match || (match[1] === '' && match[2] === '')) return null;
  if (match[1] === '') {
    const count = Number(match[2]);
    if (count === 0 || size === 0) return 'unsatisfiable';
    return { first: Math.max(0, size - count), last: size - 1 };
  }
  const first = Number(match[1]);
  if (match[2] !== '' && Number(match[2]) < first) return null;
  if (first >= size) return 'unsatisfiable';
  const last = match[2] === '' ? size - 1 : Math.min(Number(match[2]), size - 1);
  return { first, last };
}

// 412 for a failed If-Match or If-Unmodified-Since, 304 for a matching
// If-None-Match or a not-modified If-Modified-Since, otherwise null.
function failedCondition(headers, object) {
  const etags = (name) => headers.get(name)?.split(',').map((t) => t.trim().replace(/^W\//, ''));
  const seconds = (date) => Math.floor(date.getTime() / 1000);
  const since = (name) => {
    const time = Date.parse(headers.get(name) ?? '');
    return Number.isNaN(time) ? null : Math.floor(time / 1000);
  };

  const ifMatch = etags('if-match');
  if (ifMatch && !ifMatch.includes('*') && !ifMatch.includes(object.httpEtag)) return 412;
  const unmodifiedSince = since('if-unmodified-since');
  if (!ifMatch && unmodifiedSince !== null && seconds(object.uploaded) > unmodifiedSince) return 412;

  const noneMatch = etags('if-none-match');
  if (noneMatch) return noneMatch.includes('*') || noneMatch.includes(object.httpEtag) ? 304 : null;
  const modifiedSince = since('if-modified-since');
  if (modifiedSince !== null && seconds(object.uploaded) <= modifiedSince) return 304;
  return null;
}
