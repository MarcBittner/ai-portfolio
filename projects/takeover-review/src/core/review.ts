import { findingsOf } from "./findings.ts";
import { count } from "./job.ts";
import { type Db, EngineDied, Pg, findMigrations, load } from "./load.ts";
import { type Probe, blank, emptyObject, makeProbe, pathText, probeFunction, probeTable, probeView, signIn } from "./probe.ts";
import { findQueries, runQuery } from "./queries.ts";
import { findUnreached, parse, unusedTables } from "./reach.ts";
import { chooseOwner, readCatalog } from "./tenancy.ts";
import { makeTwins } from "./twins.ts";
import type { Files, Job, ObjectResult, Result, StageName, Step } from "./types.ts";

export type Event = { type: "stage"; label: string } | { type: "step"; step: Step } | { type: "progress"; result: Result };

/** Signs that browsers talk to the database themselves: a hosted client, its folder, or nothing but a schema. */
const looksDirect = (files: Files): boolean =>
  Object.keys(files).every((name) => name.endsWith(".sql")) || Object.entries(files).some(([name, text]) => /(^|\/)supabase\//.test(name) || (name.endsWith("package.json") && /supabase|postgrest/.test(text)));

export async function review(job: Job, db: Db, emit: (event: Event) => void = () => {}): Promise<Result> {
  const { files, options } = job;
  const pg = new Pg(db, (step) => emit({ type: "step", step }));
  const direct = options.direct ?? looksDirect(files);
  const result: Result = {
    app: job.app, files: Object.keys(files).length, lines: 0, direct, options, stages: [], migrations: findMigrations(files), statements: 0, failures: [],
    owner: null, objects: [], queries: [], findings: [], unreached: { files: [], exports: [], packages: [], tables: [], lines: 0 },
    seed: [], marks: [], signIn: { anon: [], member: [] }, counts: { tried: 0, unchecked: 0, reached: 0 }, stopped: null,
  };
  result.lines = Object.values(files).reduce((sum, text) => sum + text.replace(/\n$/, "").split("\n").length, 0);
  const stage = async <T>(name: StageName, label: string, body: () => Promise<T> | T): Promise<T> => {
    emit({ type: "progress", result });
    emit({ type: "stage", label });
    const start = performance.now();
    try {
      return await body();
    } finally {
      result.stages.push({ name, label, ms: Math.round(performance.now() - start) });
      count(result);
      emit({ type: "progress", result });
    }
  };
  try {
    await run(stage, pg, files, result, () => { count(result); emit({ type: "progress", result }); });
  } catch (error) {
    if (!(error instanceof EngineDied)) throw error;
    result.stopped = { ...pg.current, stage: result.stages.at(-1)?.label ?? "", reason: error.message };
  }
  count(result);
  return result;
}

async function run(stage: <T>(name: StageName, label: string, body: () => Promise<T> | T) => Promise<T>, pg: Pg, files: Files, result: Result, save: () => void): Promise<void> {
  const { options } = result;
  const { reached, found } = await stage("read code", "Read the code", () => {
    const sources = parse(files);
    const { reached, ...unreached } = findUnreached(files, sources);
    result.unreached = { ...unreached, tables: [] };
    return { reached, found: findQueries(sources, reached, options.sessionHelpers) };
  });

  const { statements, failures } = await stage("load", `Load ${result.migrations.length} ${result.migrations.length === 1 ? "migration" : "migrations"}`, () => load(pg, files, options));
  result.statements = statements.length;
  result.failures = failures;

  const chosen = await stage("owner", "Find who owns a row", async () => {
    const catalog = await readCatalog(pg);
    const picked = chooseOwner(catalog, options.owner);
    result.objects = [
      ...[...catalog.tables.values()].filter((t) => t.name !== "auth.users").map((t) => emptyObject(t.kind === "table" ? "table" : "view", t.name)),
      ...catalog.functions.map((f) => emptyObject("function", f.name)),
    ].sort((a, b) => ["table", "view", "function"].indexOf(a.kind) - ["table", "view", "function"].indexOf(b.kind));
    for (const failure of failures) {
      const name = failure.affects;
      if (!name || name.startsWith("auth.")) continue;
      const kind = /^create[\w\s]*\bfunction/i.test(failure.sql) ? "function" : /^create[\w\s]*\bview/i.test(failure.sql) ? "view" : "table";
      const reason = `A statement for it failed: ${failure.file} line ${failure.line}: ${failure.message}`;
      const at = result.objects.findIndex((o) => o.name === name);
      if (at >= 0) result.objects[at] = emptyObject(result.objects[at]!.kind, name, reason);
      else result.objects.push(emptyObject(kind, name, reason));
    }
    return picked;
  });
  const everywhere = (reason: string): void => { result.objects = result.objects.map((o) => emptyObject(o.kind, o.name, reason)); };
  if (!chosen) return everywhere("No table was found that others lead to, so nobody owns these rows yet.");
  const { model, choice } = chosen;
  result.owner = choice;
  result.unreached.tables = unusedTables(files, reached, statements, model);

  const twins = await stage("twins", `Create two ${choice.label.toLowerCase()}s`, () => makeTwins(pg, model, options));
  result.seed = twins.seed;
  for (const [name, why] of twins.unfilled) {
    const object = result.objects.find((o) => o.name === name);
    if (object) Object.assign(object, emptyObject(object.kind, name, why.reason), { unfilled: why });
  }
  const blocked = [model.owner, model.users].find((table) => twins.unfilled.has(table.name));
  if (blocked) return everywhere(`Two customers could not be made, because ${blocked.name} could not be filled: ${twins.unfilled.get(blocked.name)!.reason}`);
  const probe: Probe = makeProbe(pg, model, twins);
  result.marks = [...probe.marks.B];
  result.signIn = { anon: signIn(probe, "anon"), member: signIn(probe, "member") };

  const broken = new Set(failures.map((f) => f.affects));
  const cells = async (object: ObjectResult): Promise<void> => {
    const table = model.tables.get(object.name);
    object.ownerPath = table ? pathText(table, model.paths.get(table.name)) : null;
    if (broken.has(object.name) || object.unfilled) return;
    const set = (reason: string, state: "unchecked" | "shared" = "unchecked"): void => { object.cells = emptyObject(object.kind, object.name, reason, state).cells; };
    if (!result.direct) return set("Switched off: only the server reaches the database, so browsers were not tried.");
    const skipped = options.skip[`try:${object.name}`];
    if (skipped) return set(skipped);
    pg.at(`try:${object.name}`);
    if (object.kind === "table") {
      const answer = options.answers[object.name];
      if (answer === "shared") {
        set("You said that everyone may read this table. Check by hand who may write to it.", "shared");
        for (const key of ["anon.change", "member.change", "member.add", "member.delete"]) object.cells[key] = blank("unchecked", "No row here belongs to one customer. Check by hand who may write to it.");
        return;
      }
      object.asks = !answer && !model.paths.get(object.name);
      if (object.asks) return set(`Nothing leads from this table to ${choice.table}. Is it shared by everyone, or private?`);
      object.cells = await probeTable(probe, table!);
    } else if (object.kind === "view") object.cells = await probeView(probe, table!);
    else {
      // Overloads share one row. The worst answer counts.
      for (const func of model.functions.filter((f) => f.name === object.name)) {
        const next = await probeFunction(probe, func);
        if (!Object.values(object.cells).some((cell) => cell.state === "reached")) object.cells = next;
      }
    }
  };
  result.objects = result.objects.filter((o, i, all) => all.findIndex((other) => other.kind === o.kind && other.name === o.name) === i);
  await stage("try", "Try every table, view and function", async () => {
    for (const object of result.objects) { await cells(object); save(); }
    result.findings = await findingsOf(probe, statements, result.objects, [], [], files);
  });
  await stage("queries", `Read ${found.length} server ${found.length === 1 ? "query" : "queries"}`, async () => {
    for (const query of found) {
      const key = `query:${query.file}:${query.line}`;
      pg.at(key, query);
      const skipped = options.skip[key];
      result.queries.push(await runQuery(pg, probe, skipped ? { ...query, problem: skipped } : query));
    }
    pg.at("findings");
    result.findings = await findingsOf(probe, statements, result.objects, result.queries, found, files);
  });
}
