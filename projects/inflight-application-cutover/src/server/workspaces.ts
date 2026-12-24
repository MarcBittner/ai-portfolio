import type { NewApplication, OldApplication } from "../shared/model";
import { sampleApplications } from "../shared/sample";

/** One visitor's records behind both account services. */
export class Workspace {
  old = new Map<string, OldApplication>(sampleApplications().map((app) => [app.id, app]));
  /** Every saved revision, so a reviewer can be told what changed since. */
  oldHistory = new Map<string, OldApplication>([...this.old.values()].map((app) => [`${app.id}@${app.revision}`, app]));
  next = new Map<string, NewApplication>();
  /** Idempotency key to the application it made and the body it was made from. */
  keys = new Map<string, { id: string; body: string }>();
  counter = 0;
}

export class Workspaces {
  private all = new Map<string, Workspace>();
  constructor(private limit = 300) {}

  get(id: string): Workspace {
    const found = this.all.get(id) ?? new Workspace();
    // Map order is insertion order: re-inserting keeps the least recently used first.
    this.all.delete(id);
    this.all.set(id, found);
    if (this.all.size > this.limit) this.all.delete(this.all.keys().next().value!);
    return found;
  }

  reset(id: string) {
    this.all.delete(id);
  }

  get size() {
    return this.all.size;
  }
}
