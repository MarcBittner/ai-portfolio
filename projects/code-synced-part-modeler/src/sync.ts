import type { ParseError, RunResult, Solid } from "./lang";

export interface Job { file: string; revision: number; source: string }
export interface Reply { file: string; revision: number; result: RunResult }
export interface LogEntry { file: string; revision: number; outcome: "applied" | "dropped" | "error"; note: string }
export interface View { solids: Solid[]; revision: number; file: string; error?: ParseError }

export type Mode = "guarded" | "naive";

// The one place that decides whether an engine reply may change the screen.
export class Session {
  private latest = new Map<string, number>();
  private good = new Map<string, View>();
  private outstanding = new Map<number, string>();
  private counter = 0;
  active: string;
  view: View;
  log: LogEntry[] = [];

  constructor(file: string, public mode: Mode = "guarded") {
    this.active = file;
    this.view = { solids: [], revision: 0, file };
  }

  submit(file: string, source: string): Job {
    const revision = ++this.counter;
    this.latest.set(file, revision);
    this.outstanding.set(revision, file);
    return { file, revision, source };
  }

  open(file: string): void {
    this.active = file;
    this.view = this.good.get(file) ?? { solids: [], revision: 0, file };
  }

  receive(reply: Reply): LogEntry {
    const { file, revision, result } = reply;
    const newest = this.latest.get(file);
    this.outstanding.delete(revision);
    let entry: LogEntry;
    if (this.mode === "guarded" && revision !== newest) {
      entry = { file, revision, outcome: "dropped", note: `older than revision ${newest}` };
    } else if (!result.ok) {
      const base = this.good.get(file) ?? { solids: [], revision: 0, file };
      if (file === this.active) this.view = { ...base, error: result.error };
      entry = { file, revision, outcome: "error", note: `${result.error.message}; last good model kept` };
    } else {
      const view: View = { solids: result.solids, revision, file };
      this.good.set(file, view);
      if (file === this.active || this.mode === "naive") this.view = view;
      const wrongFile = file !== this.active;
      entry = {
        file, revision, outcome: "applied",
        note: wrongFile ? (this.mode === "naive" ? "drawn over a different open file" : "saved for when the file is opened") : `${result.solids.length} shapes`,
      };
    }
    this.log = [entry, ...this.log].slice(0, 30);
    return entry;
  }

  inSync(): boolean {
    return this.view.file === this.active && this.view.revision === (this.latest.get(this.active) ?? 0);
  }

  pending(): boolean {
    return [...this.outstanding.values()].includes(this.active);
  }
}
