import { checkBoundary, imageProblem, parseDestination, stepLabel, unchecked, type Destination } from "./boundary.ts";
import { runDatabase, type Sql } from "./database.ts";
import { codeOf, containers, isMigrationJob, LONG_LIVED, parseImage, parseManifests, place, podOf, releaseName, syncSteps, type Obj } from "./manifests.ts";
import { parseQueries } from "./sql.ts";
import type { Bundle, DbRun, Failure, Finding, Lost, QueryResult } from "./types.ts";

export interface Cell {
  /** releases whose pods run during this step */
  runs: string[];
  state: "ok" | "broken" | "no queries" | "absent";
  failures: Failure[];
  /** the new pods of this step cannot start */
  blocked: boolean;
}

export interface WayBack {
  ok: boolean;
  failures: Failure[];
  lost: Lost[];
  missingImages: string[];
}

export interface StepReport {
  label: string;
  phase: string;
  applies: string[];
  migrates: boolean;
  arrival: "ok" | "stops" | "not reached";
  cells: Cell[];
  back: WayBack;
}

export type Case = "go" | "stranded" | "safe stop" | "no way back" | "leaves" | "new release breaks";

export interface Report {
  from: string;
  to: string;
  destination: Destination;
  steps: StepReport[];
  workloads: string[];
  /** run now and are not part of the release, so they keep sending the same SQL */
  untouched: string[];
  findings: Finding[];
  /** index of the step where the sync stops, or null */
  stop: number | null;
  verdict: { go: boolean; case: Case; headline: string; reason: string };
  db: DbRun;
  notes: string[];
  unchecked: string[];
}

const broke = (rs: QueryResult[], at: "before" | "after", release: Failure["release"]): Failure[] =>
  rs
    .filter((r) => r[at] !== null && (release === "candidate" || r.before === null))
    .map((r) => ({ workload: r.query.workload, query: r.query.name, sql: r.query.sql, release, error: r[at]! }));

export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export async function rehearse(pg: Sql, bundle: Bundle): Promise<Report> {
  const running = parseManifests("running", bundle.running);
  const candidate = parseManifests("candidate", bundle.candidate);
  const d = parseDestination(bundle.destination);
  const db = await runDatabase(
    pg, bundle.schema, bundle.migrations,
    parseQueries("runningQueries", bundle.runningQueries),
    parseQueries("candidateQueries", bundle.candidateQueries),
  );
  return judge(running, candidate, d, db);
}

/** Everything below is plain logic on parsed files and the answers PostgreSQL gave. */
export function judge(running: Obj[], candidate: Obj[], d: Destination, db: DbRun): Report {
  const from = releaseName(running, "the running release");
  let to = releaseName(candidate, "the new release");
  if (to === from) to = `${to} (new)`;
  const steps = syncSteps(candidate);
  const notes: string[] = [];
  const findings = checkBoundary(candidate, running, d);

  const migrateStep = steps.findIndex((s) => s.objects.some(isMigrationJob));
  if (db.statements && migrateStep < 0) notes.push("No Job in the new release runs the migration, so it is treated as run by hand before the sync.");
  if (db.migrationError) {
    const e = db.migrationError;
    findings.push({
      kind: "stop", step: Math.max(migrateStep, 0), object: e.file, title: `${e.file} fails on the tables of the destination`,
      why: `${e.error}. Flyway undoes this file and keeps the files before it.`, line: e.line, found: `line ${e.line}`, controls: ["CM-4"],
      todo: "Correct the migration under Use your own release.",
    });
  }
  findings.sort((a, b) => Number(b.kind === "stop") - Number(a.kind === "stop") || a.step - b.step || a.line - b.line);
  const stop = findings[0]?.kind === "stop" ? findings[0].step : null;

  const ids = (os: Obj[]) => os.filter((o) => LONG_LIVED.has(o.kind) && place(o));
  const old = new Map(ids(running).map((o) => [o.name, o]));
  const fresh = new Map(ids(candidate).map((o) => [o.name, o]));
  const workloads = [...new Set([...old.keys(), ...fresh.keys()])];
  const stepOf = (name: string) => {
    const o = fresh.get(name);
    return o ? steps.findIndex((s) => s.objects.includes(o)) : steps.length;
  };
  const changed = (name: string) => {
    const [a, b] = [old.get(name), fresh.get(name)];
    return !a || !b || codeOf(a) !== codeOf(b);
  };
  const baseline = db.running.filter((r) => r.before !== null);
  for (const r of baseline) notes.push(`"${r.query.workload}: ${r.query.name}" already fails on the tables as they are now, so it is not counted: ${r.before}`);
  for (const [rs, file] of [[db.running, from], [db.candidate, to]] as const)
    for (const w of new Set(rs.map((r) => r.query.workload)))
      if (!workloads.includes(w)) notes.push(`The SQL of ${file} names "${w}", and no such workload is in the manifests.`);
  if (db.rewritten.length) notes.push(`The migration rewrites ${db.rewritten.join(" and ")} from end to end. On a large table nobody can read or write it for that time.`);

  const jobBlocked = findings.some((f) => f.kind === "stop" && candidate.some((o) => isMigrationJob(o) && f.object === `Job ${o.name}`));
  const migrated = (k: number) => db.statements > 0 && k >= migrateStep && !(jobBlocked && k === migrateStep);
  const queriesOf = (rs: QueryResult[], w: string) => rs.filter((r) => r.query.workload === w);

  const cell = (w: string, k: number): Cell => {
    const at = stepOf(w);
    const blocked = findings.some((f) => f.kind === "stop" && f.step === k && k === at && f.object.endsWith(` ${w}`));
    const recreate = fresh.get(w)?.spec.strategy?.type === "Recreate";
    const isNew = old.has(w) ? changed(w) && k >= at : k >= at;
    const oldRuns = old.has(w) && (!changed(w) || k < at || blocked || (k === at && !recreate));
    const newRuns = isNew && !blocked;
    const failures: Failure[] = [];
    const proof: QueryResult[] = [];
    const now = migrated(k) ? "after" : "before";
    if (oldRuns) {
      const rs = queriesOf(db.running, w);
      proof.push(...rs);
      failures.push(...broke(rs, now, "running"));
    }
    if (newRuns) {
      const rs = queriesOf(db.candidate, w);
      proof.push(...rs);
      // In the migration's own wave the order of pods and job is open, so both table shapes count.
      if (now === "after" && k === migrateStep && k === at) failures.push(...broke(rs, "before", "candidate"));
      failures.push(...broke(rs, now, "candidate"));
    }
    const runs = [...(oldRuns ? [from] : []), ...(newRuns ? [to] : [])];
    const state = !runs.length ? "absent" : failures.length ? "broken" : proof.length ? "ok" : "no queries";
    return { runs, state, failures, blocked };
  };

  const wayBack = (k: number): WayBack => {
    const moved = [...old.keys()].filter((w) => changed(w) && stepOf(w) <= k);
    const tablesMoved = migrated(k);
    const needed = [
      ...moved.map((w) => old.get(w)!),
      // going back is a sync too: it runs the hooks of the old release again
      ...(moved.length || tablesMoved ? running.filter((o) => podOf(o) && ["PreSync", "PostSync"].includes(place(o)?.phase ?? "")) : []),
    ];
    const refs = needed.flatMap((o) => containers(podOf(o) ?? {}).map((c) => String(c.image ?? ""))).filter((ref) => ref && imageProblem(ref, d));
    const missingImages = [...new Set(refs)].map((ref) => {
      const i = parseImage(ref);
      return `${i.repository}:${i.digest ?? i.tag}`;
    });
    const failures = tablesMoved ? broke(db.running.filter((r) => old.has(r.query.workload)), "after", "running") : [];
    const lost = tablesMoved ? db.lost : [];
    return { ok: !failures.length && !lost.length && !missingImages.length, failures, lost, missingImages };
  };

  const reports: StepReport[] = steps.map((s, k) => ({
    label: stepLabel(s),
    phase: s.phase,
    applies: s.objects.map((o) => `${o.kind} ${o.name}`),
    migrates: k === migrateStep && db.statements > 0,
    arrival: stop === null || k < stop ? "ok" : k === stop ? "stops" : "not reached",
    cells: workloads.map((w) => cell(w, k)),
    back: wayBack(k),
  }));

  if (db.statements) {
    const silent = workloads.filter((w) => old.has(w) && !queriesOf(db.running, w).length);
    if (silent.length) notes.push(`No SQL is listed for ${silent.join(", ")} in ${from}. If it uses this database, the way back is not proven for it.`);
    const silentNew = workloads.filter((w) => fresh.has(w) && changed(w) && !queriesOf(db.candidate, w).length);
    if (silentNew.length) notes.push(`No SQL is listed for ${silentNew.join(", ")} in ${to}.`);
  }

  return {
    from, to, destination: d, steps: reports, workloads, untouched: workloads.filter((w) => !changed(w)), findings, stop, db, notes, unchecked: unchecked(d),
    verdict: decide(from, to, d, reports, findings, stop, workloads),
  };
}

function backReason(b: WayBack, from: string): string {
  const parts = [
    b.failures.length ? `${count(b.failures.length, "statement")} of ${from} ${b.failures.length === 1 ? "fails" : "fail"} on the changed tables` : "",
    b.lost.length ? `${b.lost.map((l) => l.what).join(" and ")} ${b.lost.length === 1 ? "is" : "are"} gone` : "",
    b.missingImages.length ? `${b.missingImages.join(" and ")} can no longer be pulled` : "",
  ].filter(Boolean);
  return parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}` : parts.join("");
}
export { backReason };

function decide(from: string, to: string, d: Destination, steps: StepReport[], findings: Finding[], stop: number | null, workloads: string[]): Report["verdict"] {
  const hold = (c: Case, headline: string, reason: string) => ({ go: false, case: c, headline, reason });
  if (stop !== null) {
    const s = steps[stop];
    const cause = findings[0];
    const at = `${s.label} stops: ${cause.title}.`;
    if (!s.back.ok)
      return hold("stranded", `${to} gets stuck half-way into ${d.name}, and ${from} cannot come back.`, `${at} By then ${backReason(s.back, from)}.`);
    return hold("safe stop", `${to} does not get into ${d.name}, but ${from} can come back.`, `${at} At that point ${from} still works.`);
  }
  const noBack = steps.find((s) => !s.back.ok);
  if (noBack)
    return hold("no way back", `${to} would get into ${d.name}, but ${from} could not come back.`, `From ${noBack.label} on, ${backReason(steps.at(-1)!.back, from)}. Any later fault has to be repaired forwards.`);
  const bad = steps.flatMap((s) => s.cells.map((c, i) => ({ s, c, w: workloads[i] }))).find((x) => x.c.state === "broken");
  if (bad)
    return hold("new release breaks", `${to} does not work on the tables it gets.`, `${bad.s.label}: "${bad.w}: ${bad.c.failures[0].query}" fails. ${bad.c.failures[0].error}`);
  if (findings.length)
    return hold("leaves", `${to} starts in ${d.name}, but not as authorised.`, `${findings[0].object}: ${findings[0].title}.`);
  return { go: true, case: "go", headline: `${to} can go into ${d.name}.`, reason: `In this rehearsal no step stops it, and ${from} can come back from each of the ${steps.length} steps.` };
}
