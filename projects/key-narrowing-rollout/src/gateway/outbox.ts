import type { Shape } from "../evidence.ts";
import type { Pair } from "../grants.ts";
import type { CallRecord } from "./handle.ts";

export interface SentCall { n: number; at: number; key: string; agent: string; epoch: number; shape: string; refused: Pair[]; wouldRefuse: Pair[]; us: number }
export interface Batch { no: number; from: number; to: number; calls: SentCall[]; shapes: Record<string, Shape> }
export interface LostRange { no: number; from: number; to: number }
export interface Report { gateway: string; boot: string; org: string; handled: number; batches: Batch[]; lost: LostRange[]; closed?: boolean }

/**
 * The reports of one gateway for one organisation. Every call has a number and every batch has a number.
 * A batch is kept until the collector says it has it. When the store is full the oldest batch goes, and its range is remembered.
 */
export class Outbox {
  handled = 0;
  paused = false;
  private nextBatch = 1;
  private open: { call: SentCall; shape: Shape }[] = [];
  private sealed: Batch[] = [];
  private lost: LostRange[] = [];
  private kept = 0;
  private max: number;
  constructor(max: number) { this.max = max; }

  add(r: CallRecord) {
    this.open.push({ call: { n: ++this.handled, at: r.at, key: r.key, agent: r.agent, epoch: r.epoch, shape: r.shape.id, refused: r.refused, wouldRefuse: r.wouldRefuse, us: r.decideUs }, shape: r.shape });
    this.kept++;
    if (this.open.length >= 50) this.seal();
    while (this.kept > this.max) {
      if (!this.sealed.length) this.seal();
      const old = this.sealed.shift()!;
      this.kept -= old.calls.length;
      this.lost.push({ no: old.no, from: old.from, to: old.to });
    }
  }
  private seal() {
    if (!this.open.length) return;
    this.sealed.push({
      no: this.nextBatch++, from: this.open[0]!.call.n, to: this.open.at(-1)!.call.n,
      calls: this.open.map((o) => o.call), shapes: Object.fromEntries(this.open.map((o) => [o.shape.id, o.shape])),
    });
    this.open = [];
  }
  get waiting() { return this.kept; }
  get hasNews() { return this.kept > 0 || this.lost.length > 0; }

  next(limit = 10): Pick<Report, "handled" | "batches" | "lost"> {
    this.seal();
    return { handled: this.handled, batches: this.sealed.slice(0, limit), lost: [...this.lost] };
  }
  /** The collector has these. An answer that never arrives means the same batches are sent again. */
  done(batches: number[], lost: number[]) {
    this.sealed = this.sealed.filter((b) => { if (!batches.includes(b.no)) return true; this.kept -= b.calls.length; return false; });
    this.lost = this.lost.filter((l) => !lost.includes(l.no));
  }
}
