// Cache in front of a slow loader: "load each key only once".
export function createCache(loader) {
  const cache = new Map();
  return async function get(key) {
    if (cache.has(key)) return cache.get(key);
    const value = await loader(key);
    cache.set(key, value);
    return value;
  };
}
