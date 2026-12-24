import type { State } from "../shared/model";

/** Applications in memory, the least recently used dropped first. Browsers keep a copy and put it back. */
export class Store {
  private items = new Map<string, State>();
  constructor(private max = 300) {}

  get(key: string): State | undefined {
    const s = this.items.get(key);
    if (s) this.touch(key, s);
    return s;
  }
  set(key: string, state: State): State {
    this.touch(key, state);
    if (this.items.size > this.max) this.items.delete(this.items.keys().next().value!);
    return state;
  }
  private touch(key: string, state: State) {
    this.items.delete(key);
    this.items.set(key, state);
  }
}
