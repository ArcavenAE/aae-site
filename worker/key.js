// The key rule of the docs Worker, apart from the handler so that tests and
// the Worker import it the same way.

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
