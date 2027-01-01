// The long task, as a DBOS workflow: one step for each reading of a page. What a finished step returned
// is all that a new worker process gets back.
import { DBOS } from "@dbos-inc/dbos-sdk";
import { library, type PacketPage } from "./library.js";
import { LARGE, READERS, checkReading, deriveClaims, parseReading, type Reading } from "./rules.js";
import { pool } from "./store.js";

export interface PageResult { position: number; page: string; reader: string; source: "recorded" | "live"; reading: Reading; chars: number }
interface Answer extends PageResult { problems: string[] }
export interface Packet {
  worker: number;
  facts: { claim: string; page: number; line: number; valued: string; status: string; paid: number; held: number | null }[];
  open: number[];
  tokens: number;
  historyTokens: number;
}

const db = pool(2);
const lib = library();
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const worker = Number(process.argv[3] ?? 0);
const pace = Number(process.env.PACE ?? 0.5);

// Tests stop the worker at an exact place: it says so and waits there to be killed.
async function holdAt(place: string) {
  if (process.env.HOLD !== place) return;
  process.send?.({ held: true });
  setInterval(() => {}, 1000);
  await new Promise(() => {});
}

const tokens = (chars: number) => Math.ceil(chars / 4);

export function packetOf(done: PageResult[]): Packet {
  const facts = done.flatMap((r) => deriveClaims(r.reading).map((c) => (
    { claim: c.claim, page: r.position, line: c.line, valued: r.reading.valuation_date, status: c.status, paid: c.paid, held: c.held })));
  const open = lib.packet.map((_, i) => i + 1).filter((n) => n > done.length);
  return { worker, facts, open, tokens: tokens(JSON.stringify({ facts, open }).length), historyTokens: tokens(done.reduce((n, r) => n + r.chars, 0)) };
}

const numbered = (page: PacketPage, trim: boolean) =>
  // Version 2 of the small reader saves tokens by leaving out unindented lines that hold no figure.
  page.text.split("\n").map((l, i) => (trim && !/\d|^\s/.test(l) ? null : `${i + 1}| ${l}`)).filter((l) => l !== null).join("\n");

async function askGateway(model: string, system: string, user: string, signal: AbortSignal | undefined) {
  const res = await fetch(`${process.env.LLM_GATEWAY_URL!.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "user-agent": "loss-run-table" },
    body: JSON.stringify({ model, max_tokens: 2000, messages: [{ role: "system", content: system }, { role: "user", content: user }] }),
    signal: signal ?? AbortSignal.timeout(20_000),
  });
  if (!res.ok) throw new Error(`the gateway answered ${res.status}`);
  const data: any = await res.json();
  return { answer: String(data.choices[0].message.content), tokensIn: Number(data.usage?.prompt_tokens) || 0, tokensOut: Number(data.usage?.completion_tokens) || 0 };
}

// One call of a model: recorded before it is made, so that a call lost with its worker is still counted.
async function call(runId: string, position: number, reader: string, source: "recorded" | "live", done: PageResult[]): Promise<Answer> {
  const page = lib.packet[position - 1];
  const spec = READERS[reader];
  const recorded = lib.recorded[reader].packet[page.id];
  const live = source === "live";
  if (worker > 1) {
    await db.query("UPDATE run SET packet = $2 WHERE id = $1 AND coalesce((packet->>'worker')::int, 0) <> $3",
      [runId, JSON.stringify(packetOf(done)), worker]);
  }
  const { rows } = await db.query(
    "INSERT INTO attempt (run, position, worker, reader, source, tokens_in, tokens_out, ms) VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING seq",
    [runId, position, worker, reader, source, live ? 0 : recorded.tokensIn, live ? 0 : recorded.tokensOut, live ? 0 : recorded.ms]);
  const seq = rows[0].seq;
  await holdAt(`in:${position}`);
  const system = lib.prompt(spec.prompt);
  const user = numbered(page, spec.trim);
  let got = recorded as { answer: string; tokensIn: number; tokensOut: number };
  let reading: Reading;
  let problems: string[];
  const started = Date.now();
  try {
    if (live) got = await askGateway(spec.model, system, user, DBOS.stepStatus?.timeoutSignal);
    else await sleep(recorded.ms * pace);
    reading = parseReading(got.answer);
    problems = checkReading(page.text, reading);
  } catch (error) {
    await db.query("UPDATE attempt SET finished = true, tokens_in = $2, tokens_out = $3, note = $4 WHERE seq = $1",
      [seq, live ? got === recorded ? 0 : got.tokensIn : got.tokensIn, live && got === recorded ? 0 : got.tokensOut, String(error).slice(0, 200)]);
    throw error;
  }
  await db.query("UPDATE attempt SET finished = true, accepted = $2, tokens_in = $3, tokens_out = $4, ms = $5, note = $6 WHERE seq = $1",
    [seq, !problems.length, got.tokensIn, got.tokensOut, live ? Date.now() - started : recorded.ms, problems.join("; ").slice(0, 300) || null]);
  return { position, page: page.id, reader, source, reading, problems, chars: system.length + user.length + got.answer.length };
}

async function read(runId: string, position: number, reader: string, done: PageResult[]): Promise<Answer> {
  if (process.env.LLM_GATEWAY_URL) {
    const answer = await DBOS.runStep(() => call(runId, position, reader, "live", done), {
      name: `ask the gateway for page ${position}`, retriesAllowed: true, maxAttempts: 2, intervalSeconds: 0.2, timeoutMS: 20_000,
    }).catch(() => null);
    if (answer && !answer.problems.length) return answer;
  }
  return DBOS.runStep(() => call(runId, position, reader, "recorded", done), { name: `read page ${position} with ${reader}` });
}

async function buildTable(runId: string, plan: Record<string, string>) {
  const done: PageResult[] = [];
  for (const [i, page] of lib.packet.entries()) {
    let answer = await read(runId, i + 1, plan[page.kind], done);
    // A reading that fails the code check is read again by the large model.
    if (answer.problems.length && answer.reader !== LARGE) answer = await read(runId, i + 1, LARGE, done);
    const { problems: _, ...result } = answer;
    done.push(result);
    await holdAt(`after:${i + 1}`);
  }
  await DBOS.runStep(async () => {
    await db.query("UPDATE run SET result = $2, state = 'done' WHERE id = $1", [runId, JSON.stringify(done)]);
  }, { name: "write the table" });
}

export const workflow = DBOS.registerWorkflow(buildTable, { name: "buildTable" });
export const closeDb = () => db.end();
