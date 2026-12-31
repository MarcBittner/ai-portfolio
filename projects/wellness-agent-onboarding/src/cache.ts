export class Cache<V> {
  hits = 0;
  misses = 0;
  private map = new Map<string, V>();
  private max: number;
  constructor(max = 200) { this.max = max; }
  get(key: string, make: () => V): { value: V; hit: boolean } {
    const found = this.map.get(key);
    if (found !== undefined) {
      this.hits++;
      this.map.delete(key);
      this.map.set(key, found);
      return { value: found, hit: true };
    }
    this.misses++;
    const value = make();
    this.map.set(key, value);
    if (this.map.size > this.max) this.map.delete(this.map.keys().next().value!);
    return { value, hit: false };
  }
}
