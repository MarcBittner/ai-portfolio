export function createCache(loader) {
  const cache = new Map();
  return function get(key) {
    if (!cache.has(key)) {
      // Store the promise itself so callers that arrive mid-load share it.
      const pending = Promise.resolve()
        .then(() => loader(key))
        .catch((err) => {
          cache.delete(key);
          throw err;
        });
      cache.set(key, pending);
    }
    return cache.get(key);
  };
}
