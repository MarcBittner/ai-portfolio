import { Books } from './books';

export const MAX_VISITORS = 200;

/** Each visitor has their own books, in memory. A restart brings the sample back. */
export class Visitors {
  private readonly kept = new Map<string, Books>();
  private readonly sample = new Books();

  get size(): number {
    return this.kept.size;
  }

  /** Whoever has not changed anything yet sees the untouched sample, so page views alone push nobody out. */
  read(id: string): Books {
    return this.touch(id) ?? this.sample;
  }

  write(id: string): Books {
    const known = this.touch(id);
    if (known) return known;
    if (this.kept.size >= MAX_VISITORS) this.forget(this.kept.keys().next().value!);
    const books = new Books();
    this.kept.set(id, books);
    return books;
  }

  forget(id: string): void {
    this.kept.get(id)?.db.close();
    this.kept.delete(id);
  }

  /** A Map keeps insertion order, so putting an entry back makes it the newest. */
  private touch(id: string): Books | undefined {
    const books = this.kept.get(id);
    if (books) {
      this.kept.delete(id);
      this.kept.set(id, books);
    }
    return books;
  }
}
