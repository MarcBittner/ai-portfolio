import { createHash } from "node:crypto";
import { Verdict } from "./types";

export interface Entry {
  seq: number;
  at: string;
  title: string;
  verdict: Verdict["verdict"];
  rules: string[];
  decision: string;
  prev: string;
  hash: string;
}

const digest = (e: Omit<Entry, "hash">) => createHash("sha256").update(JSON.stringify(e)).digest("hex");

export class EvidenceLog {
  readonly entries: Entry[] = [];
  private readonly max = 200;

  append(title: string, v: Verdict, decision: string, at = new Date().toISOString()): Entry {
    const body = { seq: (this.entries.at(-1)?.seq ?? 0) + 1, at, title: title.slice(0, 120), verdict: v.verdict, rules: [...new Set(v.findings.map((f) => f.rule))], decision, prev: this.entries.at(-1)?.hash ?? "0".repeat(64) };
    const e = { ...body, hash: digest(body) };
    this.entries.push(e);
    if (this.entries.length > this.max) this.entries.shift();
    return e;
  }

  verify(): { ok: boolean; brokenAt: number | null } {
    for (let i = 0; i < this.entries.length; i++) {
      const { hash, ...rest } = this.entries[i];
      if ((i > 0 && rest.prev !== this.entries[i - 1].hash) || digest(rest) !== hash) return { ok: false, brokenAt: rest.seq };
    }
    return { ok: true, brokenAt: null };
  }
}
