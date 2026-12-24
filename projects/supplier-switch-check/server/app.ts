import { randomUUID } from "node:crypto";
import { existsSync } from "node:fs";
import { join } from "node:path";
import fastifyStatic from "@fastify/static";
import Fastify, { type FastifyInstance, type FastifyReply, type FastifyRequest } from "fastify";
import { CalculatorGone, CalculatorRefused, Desk } from "./calculator.js";
import { check, DoesNotFit, type DefinitionChoice, type Description, type LenderRule } from "./exchange.js";
import { writtenDate } from "./importers/fields.js";
import { importEntry, pairFiles, rawRecords, sha256, splitFile } from "./importers/index.js";
import { ALL_RULES, DRAFT_RULES, NotRecognised, type Entry, type Rules } from "./importers/types.js";
import { ROOT } from "./paths.js";
import { decide, type Choice } from "./report.js";
import { jobFor, Runner, type Report } from "./runner.js";
import { readRates, samplePeople, type Rates } from "./sample/generate.js";
import { MemoryStore, PgStore, type RunOptions, type Store } from "./store.js";

const HOUR = 3_600_000;
const MOST_IN_LINE = 20;
const MOST_RUNS_KEPT = 40;
const MOST_OWN_FILES = 4;
export const MOST_OWN_BYTES = 5 * 1024 * 1024;
const DEFAULT_RULE: LenderRule = { min_income: "3500", max_days_below_zero: 5 };
const V2: DefinitionChoice = { base: "v2", edit: null };

class Refusal extends Error {
  constructor(readonly status: 404 | 409 | 413 | 422, message: string) { super(message); }
}
const isUuid = (s: string) => /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(s);
type Body = Record<string, unknown>;
type WithId = { Params: { id: string } };
type WithPerson = { Params: { id: string; person: string } };

export interface Settings { databaseUrl: string; pauseMs?: number; rates?: Rates }

export async function buildApp(settings: Settings): Promise<FastifyInstance> {
  const rates = settings.rates ?? readRates(join(ROOT, "sample/rates.json"));
  const pauseMs = settings.pauseMs ?? 15;
  const db = await PgStore.connect(settings.databaseUrl);
  await db.loadSample(samplePeople(rates));

  const desk = new Desk();
  const about = (await desk.ask({ op: "describe" })).description as Description;
  const own = new Map<string, { store: MemoryStore; at: number }>();
  const storeOf = (id: string): Store => own.get(id)?.store ?? db;
  const runner = new Runner(() => about.causes, async (id) => ((await storeOf(id).run(id)) ? storeOf(id).results(id) : null));

  const baseOptions = (kind: RunOptions["kind"]): RunOptions => ({
    kind, rules: kind === "suppliers" ? DRAFT_RULES : ALL_RULES, left: kind === "suppliers" ? V2 : { base: "v1", edit: null }, right: V2,
    lender_rule: DEFAULT_RULE, fetched_on: rates.fetched_on, previous: null,
  });
  const begin = async (store: Store, options: RunOptions, shared: boolean, pause: number) => {
    const id = randomUUID();
    const total = await store.createRun(id, options, shared);
    void runner.start({ id, store, options, shared, total, done: 0, pause_ms: pause });
    return id;
  };
  for (const r of await db.unfinished()) {
    const open = await db.open(r.id);
    const total = rates.people + 6;
    void runner.start({ id: r.id, store: db, options: r.options, shared: r.shared, total, done: total - open, pause_ms: 0 });
  }
  const base = { suppliers: await begin(db, baseOptions("suppliers"), true, 0), definitions: await begin(db, baseOptions("definitions"), true, 0) };

  const sweep = setInterval(() => {
    for (const [id, o] of own) if (Date.now() - o.at > HOUR && !runner.live(id)) own.delete(id);
    void db.sweep(HOUR, MOST_RUNS_KEPT).catch(() => undefined);
  }, 60_000);

  const app = Fastify({ logger: false, bodyLimit: 64 * 1024 });
  app.addHook("onClose", async () => {
    clearInterval(sweep);
    desk.close();
    await Promise.all([base.suppliers, base.definitions].map((id) => runner.whenDone(id)));
    await db.close();
  });
  app.setErrorHandler((e: Error & { statusCode?: number }, _req, reply) => {
    if (e instanceof Refusal) return reply.code(e.status).send({ error: e.message });
    if (e instanceof NotRecognised || e instanceof DoesNotFit || e instanceof CalculatorRefused) return reply.code(422).send({ error: e.message });
    if (e instanceof CalculatorGone) return reply.code(409).send({ error: "The calculator stopped. Try again." });
    if (e.statusCode === 413) return reply.code(413).send({ error: "The two files together may hold at most 5 MB" });
    if (e.statusCode && e.statusCode < 500) return reply.code(e.statusCode).send({ error: "The request could not be read" });
    // The message could hold a visitor's data, so only its kind goes to the log.
    console.error(`unexpected ${e.name}`);
    return reply.code(500).send({ error: "Something went wrong on our side" });
  });

  const find = async (id: string) => {
    const run = isUuid(id) ? await storeOf(id).run(id) : null;
    if (!run) throw new Refusal(404, "This run is gone. Runs are removed after an hour.");
    return { run, store: storeOf(id) };
  };
  const finished = async (id: string) => {
    const found = await find(id);
    if (found.run.state !== "done") throw new Refusal(409, "This run has not finished");
    return found;
  };
  const lenderRule = (rule: unknown) => {
    try { return check<LenderRule>("lender_rule", rule); } catch { throw new Refusal(422, "The lender's rule needs an income such as 3500 or 3500.50 and a whole number of days from 0 to 90"); }
  };
  const optionsFrom = (body: Body, kind: RunOptions["kind"]) => {
    const r = (body.rules ?? ALL_RULES) as Rules;
    if (Object.keys(ALL_RULES).some((k) => typeof r[k as keyof Rules] !== "boolean")) throw new Refusal(422, "rules needs direction, join_pending and own_transfers");
    const pick = (name: string, otherwise: DefinitionChoice) => {
      const c = check<DefinitionChoice>("definition_choice", body[name] ?? otherwise);
      if (!Object.hasOwn(about.definitions, c.base)) throw new Refusal(422, `There is no definition called ${c.base}`);
      return c;
    };
    const right = pick("right", V2);
    return {
      kind, rules: kind === "suppliers" ? { direction: r.direction, join_pending: r.join_pending, own_transfers: r.own_transfers } : ALL_RULES,
      left: kind === "suppliers" ? right : pick("left", { base: "v1", edit: null }), right,
      lender_rule: lenderRule(body.lender_rule ?? DEFAULT_RULE),
    };
  };
  const roomInLine = () => { if (runner.inLine >= MOST_IN_LINE) throw new Refusal(409, "Too many runs are waiting. Try again in a minute."); };

  app.get("/health", async (_req, reply) => {
    try { await db.pool.query("select 1"); } catch { return reply.code(424).send({ status: "database does not answer" }); }
    return { status: "ok" };
  });
  app.get("/api/about", async () => ({ ...about, base, lender_rule: DEFAULT_RULE, draft_rules: DRAFT_RULES, rates, most_own_bytes: MOST_OWN_BYTES }));

  app.post("/api/runs", async (req, reply) => {
    const body = (req.body ?? {}) as Body;
    const kind = body.kind === "definitions" ? "definitions" : "suppliers";
    const from = typeof body.from === "string" ? await find(body.from) : null;
    const options = optionsFrom(body, kind);
    roomInLine();
    const store = from?.store ?? db;
    // What the run before hid is only worth telling when nothing but the importer rules changed.
    const { rules: _a, previous: _b, ...then } = from?.run.options ?? {};
    const { rules: _c, ...now } = options;
    const comparable = from?.run.state === "done" && kind === "suppliers" && JSON.stringify({ ...now, fetched_on: from.run.options.fetched_on }) === JSON.stringify(then);
    const id = await begin(store, { ...options, fetched_on: from?.run.options.fetched_on ?? rates.fetched_on, previous: comparable ? from.run.id : null },
      false, store === db ? pauseMs : 0);
    if (store instanceof MemoryStore) own.set(id, { store, at: Date.now() });
    return reply.code(201).send({ id });
  });

  app.post("/api/own", { bodyLimit: 2 * MOST_OWN_BYTES }, async (req, reply) => {
    const body = (req.body ?? {}) as Body;
    const { current, next } = body;
    if (typeof current !== "string" || typeof next !== "string") throw new Refusal(422, "Both files are needed");
    if (Buffer.byteLength(current) + Buffer.byteLength(next) > MOST_OWN_BYTES) throw new Refusal(413, "The two files together may hold at most 5 MB");
    if (body.fetched_on && !writtenDate(body.fetched_on)) throw new Refusal(422, "The fetch date must be YYYY-MM-DD");
    const options = optionsFrom(body, "suppliers");
    roomInLine();
    const pairs = pairFiles(splitFile(current), splitFile(next), writtenDate(body.fetched_on) ?? undefined);
    const stores = [...new Set([...own.values()].map((o) => o.store))];
    if (stores.length >= MOST_OWN_FILES) {
      const idle = stores.find((s) => ![...own].some(([id, o]) => o.store === s && runner.live(id)));
      if (!idle) throw new Refusal(409, "Other visitors are using all the memory for own files. Try again in a minute.");
      for (const [id, o] of own) if (o.store === idle) own.delete(id);
    }
    const store = new MemoryStore(pairs.people, pairs.notes);
    const id = await begin(store, { ...options, fetched_on: pairs.fetched_on, previous: null }, false, 0);
    own.set(id, { store, at: Date.now() });
    return reply.code(201).send({ id });
  });

  app.get<WithId>("/api/runs/:id", async (req) => {
    const { run, store } = await find(req.params.id);
    const live = runner.live(run.id);
    const report = run.report as Report | null;
    const total = live?.total ?? report?.summary?.people ?? 0;
    return {
      id: run.id, state: run.state === "open" ? live?.state ?? "running" : run.state, options: run.options, own_files: store instanceof MemoryStore,
      notes: store instanceof MemoryStore ? store.notes : [], shared: run.shared, total, done: live?.done ?? total,
      place: runner.place(run.id), process: live?.calculator?.pid ?? null, events: live?.events ?? report?.events ?? [],
      summary: report?.summary ?? null, measured: report?.measured ?? null, error: report?.error ?? null,
    };
  });
  app.post<WithId>("/api/runs/:id/stop-calculator", async (req) => {
    const { run } = await find(req.params.id);
    if (run.shared) throw new Refusal(409, "This run belongs to every visitor. Start your own with Compare again.");
    const pid = runner.stop(run.id);
    if (pid === null) throw new Refusal(409, "No calculator is working on this run right now");
    return { killed: pid };
  });

  app.get<WithId>("/api/runs/:id/people", async (req) => {
    const { store, run } = await finished(req.params.id);
    return (await store.results(run.id)).map(({ person, result: r }) => ({
      person, changed: r.changed, answers: [r.left.answer, r.right.answer], income: [r.left.values.average_income, r.right.values.average_income],
      causes: Object.keys(r.causes), answer_causes: r.answer_causes, moved: r.moved.length,
    }));
  });

  const onePerson = async (id: string, person: string) => {
    const { store, run } = await finished(id);
    const [saved, raw] = [await store.result(run.id, person), await store.raw(person)];
    if (!saved || !raw) throw new Refusal(404, "There is no such person in this run");
    return { store, run, saved, raw, entries: { left: JSON.parse(raw.current.body) as Entry, right: JSON.parse(raw.next.body) as Entry } };
  };
  app.get<WithPerson>("/api/runs/:id/people/:person", async (req) => {
    const { run, saved, raw, entries } = await onePerson(req.params.id, req.params.person);
    const answer = await desk.ask(jobFor(saved.person, raw, run.options, true));
    if (run.options.kind === "definitions") entries.right = entries.left;
    const side = (entry: Entry, rules: Rules) => {
      const i = importEntry(entry, rules);
      return { format: i.supplier, accounts: i.accounts, not_used: i.fates.filter((f) => f.outcome !== "used") };
    };
    return { ...saved, detail: answer.detail, files: { left: side(entries.left, ALL_RULES), right: side(entries.right, run.options.rules) } };
  });
  app.get<{ Params: { id: string; person: string; side: string; ref: string } }>("/api/runs/:id/people/:person/raw/:side/:ref", async (req) => {
    const { run, entries } = await onePerson(req.params.id, req.params.person);
    const side = req.params.side === "right" && run.options.kind === "suppliers" ? "right" : "left";
    const record = rawRecords(entries[side])[Number(req.params.ref)];
    if (record === undefined) throw new Refusal(404, "There is no such record");
    return { record };
  });
  app.post<WithPerson>("/api/runs/:id/people/:person/rebuild", async (req) => {
    const { run, saved, raw } = await onePerson(req.params.id, req.params.person);
    const again = await desk.ask(jobFor(saved.person, raw, run.options, false));
    const hashes = (r: typeof saved.result, result_hash: string) => ({
      raw_current: r.left.raw_hash, raw_new: r.right.raw_hash, rules: r.right.rules_hash, definition: r.right.definition_hash, result: result_hash,
    });
    const [stored, rebuilt] = [hashes(saved.result, saved.result_hash), hashes(again.result!, again.result_hash!)];
    const untouched = sha256(raw.current.body) === raw.current.sha256 && sha256(raw.next.body) === raw.next.sha256;
    return { same: untouched && JSON.stringify(stored) === JSON.stringify(rebuilt), stored, rebuilt };
  });

  app.post<WithId>("/api/runs/:id/decision", async (req) => {
    const { run, store } = await finished(req.params.id);
    const choice = (req.body as Body | null)?.choice as Choice;
    if (run.options.kind !== "suppliers") throw new Refusal(409, "A decision needs a comparison of two suppliers");
    if (!["everyone", "nobody", "matching"].includes(choice)) throw new Refusal(422, "choice must be everyone, nobody or matching");
    const s = (run.report as Report).summary!;
    if (choice === "everyone" && s.answer + s.reason) throw new Refusal(409, `${s.answer + s.reason} people would get a different answer or reason, so not everyone can switch`);
    return decide(await store.results(run.id), run.options, about.causes, choice);
  });

  app.post("/api/reset", async (req) => {
    const runs = ((req.body ?? {}) as Body).runs;
    // Only the visitor's own browser knows these ids; the sample itself never changes.
    for (const id of Array.isArray(runs) ? runs.slice(0, 200) : []) {
      if (typeof id !== "string" || !isUuid(id) || runner.live(id)) continue;
      await storeOf(id).deleteRun(id);
      own.delete(id);
    }
    return { base };
  });

  app.get<{ Params: { name: string } }>("/api/example/:name", async (req, reply) => {
    const side = req.params.name === "current.json" ? "current" : req.params.name === "new.json" ? "next" : null;
    if (!side) throw new Refusal(404, "There is no such file");
    const entries = [...samplePeople(rates, { only: "hand" })].map((p) => p[side]);
    void reply.header("content-disposition", `attachment; filename=${req.params.name}`);
    return { format: entries[0]!.format, people: entries.map(({ person, fetched_at, payload }) => ({ person, fetched_at, payload })) };
  });

  const web = join(ROOT, "dist/web");
  if (existsSync(web)) {
    await app.register(fastifyStatic, { root: web, cacheControl: false, setHeaders: (res, path) => { res.header("cache-control", path.endsWith(".html") ? "no-cache" : "public, max-age=31536000, immutable"); } });
  }
  app.setNotFoundHandler((_req: FastifyRequest, reply: FastifyReply) => reply.code(404).send({ error: "Not found" }));
  app.decorate("runner", runner);
  app.decorate("db", db);
  return app;
}

declare module "fastify" {
  interface FastifyInstance { runner: Runner; db: PgStore }
}
