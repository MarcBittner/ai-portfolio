import type { Job } from "./engine/types.js";

export interface Candidate {
  name: string;
  job: Job;
  /** SQL that has to run in production first. */
  migration?: string;
}

const EXPORTED = /export\s+(async\s+)?function\s+\w+\s*\(/;
const LOG_TABLE = "CREATE TABLE request_log (id text PRIMARY KEY, answer jsonb);";

/** Adds FOR UPDATE to each plain SELECT ... FROM that is written as one string. */
export function lockReads(code: string): string {
  return code.replace(/(["'`])(\s*SELECT\b(?:(?!\1)[^\\])*)\1/gi, (whole, quote: string, sql: string) => {
    if (!/\bFROM\b/i.test(sql) || /\bFOR\s+(NO KEY UPDATE|UPDATE|SHARE|KEY SHARE)\b/i.test(sql)) return whole;
    if (/\b(count|sum|min|max|avg)\s*\(|\bGROUP BY\b|\bDISTINCT\b/i.test(sql)) return whole;
    return `${quote}${sql.trimEnd().replace(/;$/, "")} FOR UPDATE${quote}`;
  });
}

const asInner = (code: string) => code.replace(EXPORTED, (_, isAsync) => `${isAsync ?? ""}function original(`);

const RETRY = `    } catch (e) {
      if (e.code !== "40001" || attempt === 3) throw e;
    }`;

export function serializable(code: string): string {
  const strict = asInner(code).replace(/(\w+)\.transaction\(\s*(?:(["'`])[A-Za-z ]+\2\s*,\s*)?/g, '$1.transaction("SERIALIZABLE", ');
  return `${strict.trimEnd()}

export async function handle(db, input, outside) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await original(db, input, outside);
${RETRY}
  }
}
`;
}

export function remember(code: string, level?: "SERIALIZABLE"): string {
  const work = `db.transaction(${level ? `"${level}", ` : ""}async (tx) => {
    const isNew = await tx.query(
      "INSERT INTO request_log (id) VALUES ($1) ON CONFLICT DO NOTHING RETURNING id", [input.requestId]);
    if (!isNew.length) {
      const [first] = await tx.query("SELECT answer FROM request_log WHERE id = $1", [input.requestId]);
      return first.answer;
    }
    const sameTransaction = { query: tx.query, transaction: (a, b) => (b ?? a)(tx) };
    const withKey = { call: (name, body) => outside.call(name, { key: input.requestId, ...body }) };
    const answer = await original(sameTransaction, input, withKey);
    await tx.query("UPDATE request_log SET answer = $2 WHERE id = $1", [input.requestId, JSON.stringify(answer)]);
    return answer;
  })`;
  const body = level
    ? `  for (let attempt = 1; ; attempt++) {
    try {
      return await ${work.replace(/\n/g, "\n    ")};
${RETRY}
  }`
    : `  return ${work};`;
  return `${asInner(code).trimEnd()}

export async function handle(db, input, outside) {
${body}
}
`;
}

/** From the smallest change to the largest. Nothing here is trusted: each one is run through every order. */
export function candidates(job: Job): Candidate[] {
  if (!EXPORTED.test(job.code)) return [];
  const locked = lockReads(job.code);
  const hasId = (v: unknown) => typeof (v as { requestId?: unknown })?.requestId === "string";
  const canLog = hasId(job.a) && hasId(job.b) && !/\brequest_log\b/.test(job.setup);
  const out: Candidate[] = [];
  const push = (name: string, code: string, migration?: string) =>
    out.push({ name, migration, job: { ...job, code, setup: migration ? `${job.setup.trimEnd().replace(/;?$/, ";")}\n${migration}` : job.setup } });
  if (locked !== job.code) push("lock the rows it reads", locked);
  push("serializable isolation with a retry", serializable(job.code));
  if (canLog) {
    if (locked !== job.code) push("lock the rows it reads, and remember each request", remember(locked), LOG_TABLE);
    push("serializable isolation with a retry, and remember each request", remember(job.code, "SERIALIZABLE"), LOG_TABLE);
  }
  return out;
}
