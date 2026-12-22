import { createHash, randomBytes } from "node:crypto";
import { CHUNK, genChunk, type RawRow } from "./gen";
import { ALL_DETECTORS, dobValid, leaks, scrubRow, type CleanRow, type Detector } from "./deid";
import { AuditLog } from "./audit";

export type ChunkRecord = { chunk: number; rows: number; stored: number; quarantined: number; duplicates: number; sha256: string };
export type Quarantined = { record_id: string | null; reason: string };

export type Run = {
  id: number;
  totalRows: number;
  chunks: number;
  status: "idle" | "running" | "failed" | "complete" | "blocked";
  committed: ChunkRecord[];
  clean: Map<string, CleanRow>;
  quarantine: Quarantined[];
  hits: Record<string, number>;
  leaks: Record<string, number>;
  leakedRows: number;
  disabled: Detector[];
  attempts: { startedAtChunk: number; endedAtChunk: number; ms: number; peakHeapMb: number; error?: string }[];
  released: boolean;
  grants: Set<string>;
  key: string;
};

export const MAX_ROWS = 120_000;

export class Platform {
  audit = new AuditLog();
  run: Run | null = null;
  seq = 0;

  start(totalRows: number, disabled: Detector[] = []): Run {
    const rows = Math.max(CHUNK, Math.min(MAX_ROWS, Math.floor(totalRows)));
    this.run = {
      id: ++this.seq, totalRows: rows, chunks: Math.ceil(rows / CHUNK), status: "idle", committed: [],
      clean: new Map(), quarantine: [], hits: {}, leaks: {}, leakedRows: 0,
      disabled: disabled.filter((d) => ALL_DETECTORS.includes(d)), attempts: [], released: false, grants: new Set(),
      key: randomBytes(16).toString("hex"),
    };
    this.audit.add("pipeline", "run.start", `run ${this.run.id}: ${rows} rows, ${this.run.chunks} chunks, detectors off: ${this.run.disabled.join(",") || "none"}`);
    return this.run;
  }

  process(crashAfter?: number): Run {
    const run = this.run;
    if (!run) throw new Error("no run");
    const from = run.committed.length;
    const t0 = performance.now();
    let peak = 0;
    run.status = "running";
    const scrubber = { key: run.key, enabled: new Set(ALL_DETECTORS.filter((d) => !run.disabled.includes(d))) };
    let c = from;
    try {
      for (; c < run.chunks; c++) {
        if (crashAfter !== undefined && c >= crashAfter) throw new Error(`worker lost after chunk ${c - 1}`);
        const n = Math.min(CHUNK, run.totalRows - c * CHUNK);
        const raw = genChunk(c, n);
        const seen = new Set<string>();
        const staged: CleanRow[] = [];
        let quarantined = 0, dup = 0;
        const sha = createHash("sha256");
        const stagedLeaks: Record<string, number> = {};
        let stagedLeakRows = 0;
        const stagedHits: Record<string, number> = {};
        const stagedQ: Quarantined[] = [];
        for (const r of raw) {
          sha.update(JSON.stringify([r.record_id, r.email, r.dob, r.note]));
          const bad = validate(r);
          if (bad) { quarantined++; stagedQ.push({ record_id: r.record_id, reason: bad }); continue; }
          const id = r.record_id as string;
          if (run.clean.has(id) || seen.has(id)) { dup++; continue; }
          seen.add(id);
          const row = scrubRow(r, scrubber, stagedHits);
          const l = leaks(row, r);
          if (l.length) { stagedLeakRows++; for (const k of l) stagedLeaks[k] = (stagedLeaks[k] ?? 0) + 1; }
          staged.push(row);
        }
        // Commit the chunk atomically: nothing above touched run state, so a crash leaves committed chunks intact.
        for (const row of staged) run.clean.set(row.record_id, row);
        run.quarantine.push(...stagedQ);
        for (const [k, v] of Object.entries(stagedHits)) run.hits[k] = (run.hits[k] ?? 0) + v;
        for (const [k, v] of Object.entries(stagedLeaks)) run.leaks[k] = (run.leaks[k] ?? 0) + v;
        run.leakedRows += stagedLeakRows;
        run.committed.push({ chunk: c, rows: n, stored: staged.length, quarantined, duplicates: dup, sha256: sha.digest("hex") });
        peak = Math.max(peak, process.memoryUsage().heapUsed / 1048576);
      }
      run.status = run.leakedRows > 0 ? "blocked" : "complete";
      run.attempts.push({ startedAtChunk: from, endedAtChunk: c - 1, ms: Math.round(performance.now() - t0), peakHeapMb: Math.round(peak) });
      this.audit.add("pipeline", run.status === "blocked" ? "gate.block" : "gate.pass",
        `run ${run.id}: ${run.clean.size} stored, ${run.quarantine.length} quarantined, ${run.leakedRows} rows with residual PII`);
    } catch (e) {
      run.status = "failed";
      run.attempts.push({ startedAtChunk: from, endedAtChunk: c - 1, ms: Math.round(performance.now() - t0), peakHeapMb: Math.round(peak), error: (e as Error).message });
      this.audit.add("pipeline", "run.fail", `run ${run.id}: ${(e as Error).message}; ${run.committed.length}/${run.chunks} chunks committed`);
    }
    return run;
  }

  release(): Run {
    const run = this.run;
    if (!run || run.status !== "complete") throw new Error("only a complete run that passed the PII gate can be released");
    run.released = true;
    this.audit.add("pipeline", "dataset.release", `run ${run.id}: ${run.clean.size} rows released to the review room`);
    return run;
  }
}

export function validate(r: RawRow): string | null {
  if (!r.record_id) return "missing record_id";
  if (!dobValid(r.dob)) return "unparseable date of birth";
  return null;
}

export function expectedStored(totalRows: number): { stored: number; quarantined: number; duplicates: number } {
  const ids = new Set<string>();
  let q = 0, d = 0;
  for (let c = 0; c * CHUNK < totalRows; c++) {
    for (const r of genChunk(c, Math.min(CHUNK, totalRows - c * CHUNK))) {
      if (validate(r)) q++;
      else if (ids.has(r.record_id as string)) d++;
      else ids.add(r.record_id as string);
    }
  }
  return { stored: ids.size, quarantined: q, duplicates: d };
}
