import { setTimeout as sleep } from "node:timers/promises";
import type { Lane } from "./lane.js";
import { HandlerRun, type HandlerError, type Op } from "./sandbox.js";
import { checkHandlerSql, type Rule } from "./sql-guard.js";
import { InputError, type Answer, type LogLine, type OrderResult, type Who } from "./types.js";

const MAX_STEPS = 40;
const MAX_TEXT = 10_000;
const ABORTS_AT_ONCE = new Set(["40001", "40P01"]);

/** `picks` says who goes first at each point where both could go; after it ends, the current request carries on. */
export interface Plan {
  compiled: string;
  rules: Rule[];
  inputs: { A: unknown; B?: unknown };
  picks: Who[];
  /** The server dies after this step of A, then the app sends the same request again as B. */
  dieAfter?: number;
}

export interface Played {
  result: OrderResult;
  /** At each step: who went, and whether the other could have gone. */
  choices: { who: Who; open: boolean }[];
}

class Request {
  steps = 0;
  flying?: { op: Op; back: Promise<void> };
  waits = false;
  answered = false;
  constructor(readonly who: Who, readonly label: string, readonly input: unknown, readonly vm: HandlerRun) {}
  get finished(): boolean {
    return !!this.vm.result && !this.vm.queue.length && !this.flying;
  }
}

const short = (v: unknown, max = 160): string => {
  const s = typeof v === "string" ? v : JSON.stringify(v);
  return s === undefined ? "" : s.length > max ? `${s.slice(0, max)}...` : s;
};

function describe(op: Op): { text: string; detail: string } {
  if (op.kind === "query") {
    const sql = String(op.payload.sql).replace(/\s+/g, " ").trim();
    return { text: sql.replace(/\$(\d+)/g, (m, n) => (op.payload.params?.[n - 1] === undefined ? m : short(op.payload.params[n - 1], 60))), detail: "" };
  }
  if (op.kind === "outside") return { text: `outside.call ${op.payload.name}`, detail: short(op.payload.body) };
  return { text: op.kind.toUpperCase(), detail: "" };
}

function outcome(op: Op, value: unknown): string {
  if (op.kind === "outside") return (value as any).repeated ? "same key: the first call is returned, nothing new happens" : "done, and no rollback can undo it";
  if (op.kind !== "query") return "";
  const rows = value as any[];
  if (Array.isArray(rows) && rows.length === 2 && Array.isArray(rows[0]) && typeof rows[1] === "number") return `${rows[1]} row${rows[1] === 1 ? "" : "s"} changed`;
  if (!rows.length && /^\s*INSERT\b/i.test(op.payload.sql) && !/\bRETURNING\b/i.test(op.payload.sql)) return "written";
  return rows.length ? short(rows.length === 1 ? rows[0] : rows) : "no rows";
}

export async function playOrder(lane: Lane, plan: Plan): Promise<Played> {
  const log: LogLine[] = [];
  const answers: Answer[] = [];
  const errorCodes: string[] = [];
  const choices: Played["choices"] = [];
  const requests: Request[] = [];
  let waited = false;
  let refusal: unknown;

  const add = (who: Who, label: string, input: unknown) => {
    const r = new Request(who, label, input, new HandlerRun(plan.compiled, input));
    requests.push(r);
    return r;
  };

  const settleAnswer = async (r: Request) => {
    if (!r.vm.result || r.answered) return;
    r.answered = true;
    let status = 200;
    let body: unknown = null;
    if ("error" in r.vm.result) {
      status = 500;
      body = r.vm.result.error;
      errorCodes.push(r.vm.result.error.code ?? "500");
    } else {
      const { status: given, ...rest } = Object(r.vm.result.value);
      if (given !== undefined && !(Number.isInteger(given) && given >= 100 && given <= 599)) throw new InputError("Handler: status must be a whole number from 100 to 599.");
      status = given ?? 200;
      body = given === undefined ? r.vm.result.value : rest;
      if ((JSON.stringify(body) ?? "").length > MAX_TEXT) throw new InputError("Handler: the answer is longer than 10,000 characters.");
    }
    answers.push({ request: r.label, status, body });
    log.push({ who: r.who, kind: "answer", text: `Answer ${status}`, detail: body && Object.keys(Object(body)).length ? short("error" in r.vm.result ? (body as HandlerError).message : body) : "" });
    await lane.record(r.label, status, r.input, body);
  };

  /** Starts the next database step of one request. BEGIN alone changes nothing in PostgreSQL, so it goes with the step after it. */
  const launch = async (r: Request): Promise<void> => {
    const op = r.vm.queue.shift()!;
    if (op.kind === "begin") {
      try {
        await lane.run(r.who, "begin", op.payload);
        r.vm.answer(op, { value: null });
      } catch (e) {
        r.vm.answer(op, { error: { message: (e as Error).message } });
      }
      return;
    }
    if (++r.steps > MAX_STEPS) throw new InputError(`Handler: more than ${MAX_STEPS} database steps in one request.`);
    if (op.kind === "query") checkHandlerSql(op.payload.sql);
    const line: LogLine = { who: r.who, kind: "step", ...describe(op) };
    log.push(line);
    let landed!: () => void;
    r.flying = { op, back: new Promise((ok) => (landed = ok)) };
    lane.run(r.who, op.kind, op.payload).then(
      (value) => {
        return { value, told: outcome(op, value) };
      },
    ).then(
      ({ value, told }) => ({ reply: { value }, told }),
      (e) => {
        if (e instanceof InputError) throw e;
        const error = { message: e.message as string, code: (e.code ?? e.driverError?.code) as string | undefined };
        return { reply: { error }, told: `${error.message}${error.code ? ` (${error.code})` : ""}` };
      },
    ).then(({ reply, told }) => {
      const target: LogLine = r.waits ? { who: r.who, kind: "resumes", text: line.text, detail: "" } : line;
      if (r.waits) log.push(target);
      target.detail = [target.detail, told].filter(Boolean).join(" · ");
      r.vm.answer(op, reply);
    }).catch((e) => { refusal ??= e; }).finally(() => {
      r.flying = undefined;
      r.waits = false;
      landed();
    });
  };

  /** Runs what is no decision: BEGIN, and ROLLBACK after an abort, which has already released every lock. */
  const free = async (r: Request) => {
    for (;;) {
      if (refusal) throw refusal;
      const next = r.vm.queue[0];
      if (!next || r.flying) break;
      if (next.kind === "begin") await launch(r);
      else if (next.kind === "rollback" && ABORTS_AT_ONCE.has(next.payload)) {
        r.vm.queue.shift();
        await lane.run(r.who, "rollback", null);
        r.vm.answer(next, { value: null });
      } else break;
    }
    if (!r.vm.result && !r.vm.queue.length && !r.flying) throw new InputError("Handler: never answers. It waits for something that is not db or outside.");
  };

  const comeBack = async (flying: Request[], ms: number) => {
    const off = new AbortController();
    await Promise.race([...flying.map((r) => r.flying!.back), sleep(ms, undefined, { signal: off.signal }).catch(() => {})]);
    off.abort();
  };

  /** Until every step in the air has either come back or is known to wait for a lock. */
  const settle = async () => {
    for (let round = 0; ; round++) {
      for (const r of requests) await free(r);
      const flying = requests.filter((r) => r.flying);
      if (!flying.length) break;
      if (round === 0) { await comeBack(flying, 4); continue; }
      const blocked = await Promise.all(flying.map(async (r) => ({ r, stuck: await lane.waiting(r.who) })));
      for (const { r, stuck } of blocked) {
        if (stuck && r.flying && !r.waits) {
          r.waits = waited = true;
          log.push({ who: r.who, kind: "waits", text: "waits for a lock the other request holds", detail: "" });
        }
      }
      const live = requests.filter((r) => r.flying);
      const stillStuck = blocked.every(({ r, stuck }) => stuck || !r.flying);
      if (stillStuck && live.length && live.length < requests.filter((r) => !r.finished).length) break;
      if (live.length) await comeBack(live, 2);
    }
    for (const r of requests) if (!r.flying) await settleAnswer(r);
  };

  const step = async (r: Request) => {
    await launch(r);
    await settle();
  };

  try {
    const a = add("A", "A", plan.inputs.A);
    if (plan.dieAfter !== undefined) {
      await settle();
      while (!a.finished && a.steps < plan.dieAfter) await step(a);
      const answered = log.findIndex((l) => l.kind === "answer");
      if (answered >= 0) log.splice(answered, 1);
      answers.length = errorCodes.length = 0;
      log.push({ who: "A", kind: "dies", text: "The server dies here. No answer reaches the app, so it sends the same request again.", detail: "" });
      await lane.kill("A");
      await lane.read("DELETE FROM answers");
      requests.length = 0;
      a.vm.dispose();
      add("B", "A again", plan.inputs.A);
    } else if ("B" in plan.inputs) {
      add("B", "B", plan.inputs.B);
    }
    await settle();
    let current: Who | undefined;
    for (;;) {
      const ready = requests.filter((r) => !r.flying && r.vm.queue.length);
      if (!ready.length) {
        if (requests.every((r) => r.finished)) break;
        await settle();
        continue;
      }
      const wanted = plan.picks[choices.length] ?? current;
      const next = ready.find((r) => r.who === wanted) ?? ready[0];
      choices.push({ who: next.who, open: ready.length > 1 });
      current = next.who;
      await step(next);
    }
    const broken: OrderResult["broken"] = [];
    for (const rule of plan.rules) {
      const rows = await lane.read(`SELECT * FROM (${rule.sql}\n) AS found LIMIT 3`).catch((e) => { throw new InputError(`Rule "${rule.name}": ${e.message}`); });
      if (JSON.stringify(rows).length > MAX_TEXT) throw new InputError(`Rule "${rule.name}": the rows it returns are too long to show.`);
      if (rows.length) broken.push({ rule: rule.name, rows });
    }
    return {
      choices,
      result: { picks: choices.map((c) => c.who).join(""), log, answers, broken, waited, errorCodes, steps: requests[0]?.steps ?? 0 },
    };
  } catch (e) {
    await lane.clean();
    throw e;
  } finally {
    for (const r of requests) r.vm.dispose();
  }
}
