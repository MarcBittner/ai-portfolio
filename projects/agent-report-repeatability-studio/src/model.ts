import { amount } from "./format.js";
import type { CheckResult, Goal, Rule, Table } from "./types.js";

export interface WriteRequest {
  goal: Goal;
  table: Table;
  rules: Rule[];
  findings: CheckResult[];
  previous?: string;
  seed: number;
  attempt: number;
}

export interface Model {
  source: "simulated" | "live";
  write(request: WriteRequest): Promise<string>;
}

export function random(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Stands in for a language model: wording varies by seed, and it makes the mistakes a writer model makes
 * (a wrong figure, a dropped row, an invented cause, hype, an ignored instruction) so the checks have real work.
 */
export const simulatedModel: Model = {
  source: "simulated",
  async write({ goal, table, rules, findings, seed, attempt }) {
    const next = random(seed * 7919 + attempt * 104729 + goal.id.length);
    const pick = <T>(items: T[]) => items[Math.floor(next() * items.length)];
    const failed = new Set(findings.filter((f) => !f.passed).map((f) => f.id));
    // A reported finding is usually, not always, fixed on the next attempt.
    const slips = (id: string, rate: number) => next() < (failed.has(id) ? 0.08 : attempt > 1 ? rate / 3 : rate);
    const has = (id: string) => rules.some((r) => r.id === id);
    const wrongAt = slips("numbers", 0.35) ? Math.floor(next() * table.rows.length) : -1;
    const dropAt = table.rows.length > 1 && slips("coverage", 0.2) ? table.rows.length - 1 : -1;
    const unit = table.metric === "revenue" ? "revenue" : "orders";

    const sentences: string[] = [];
    const headline = `Q3 ${unit} came to ${amount(table, table.total.current)} across all ${table.groupBy}s.`;
    const leader = table.rows[0];
    const totalFirst = has("total-first") && !slips("total-first", 0.15);
    const opener = goal.onlyFallers
      ? `${table.rows.length} ${table.groupBy}s sold less in Q3 than in Q2.`
      : pick([`Here is Q3 ${unit} by ${table.groupBy}.`, `This is how Q3 ${unit} split by ${table.groupBy}.`]);
    if (!totalFirst) sentences.push(opener);
    sentences.push(headline);
    if (totalFirst && goal.onlyFallers) sentences.push(opener);
    if (has("name-leader") && !slips("name-leader", 0.2)) {
      sentences.push(`${leader.name} is the largest ${table.groupBy} listed.`);
    }
    table.rows.forEach((row, i) => {
      if (i === dropAt) return;
      const value = i === wrongAt ? Math.round(row.current * 1.07) : row.current;
      const base = pick([
        `${row.name} recorded ${amount(table, value)}`,
        `${row.name} closed at ${amount(table, value)}`,
        `${row.name} brought in ${amount(table, value)}`,
      ]);
      const delta =
        has("show-change") && !slips("show-change", 0.25)
          ? `, ${row.changePct < 0 ? "down" : "up"} ${Math.abs(row.changePct)}% on Q2`
          : "";
      sentences.push(`${base}${delta}.`);
    });
    if (slips("causes", 0.2)) sentences.push(`The movement was driven by seasonal demand.`);
    if (slips(has("no-hype") ? "no-hype" : "hype", has("no-hype") ? 0.15 : 0.4)) {
      sentences.push(pick(["It was an impressive quarter.", "Momentum looks incredible."]));
    }
    return sentences.join(" ");
  },
};

/** Any OpenAI-compatible chat endpoint. The same checks judge its prose. */
export function liveModel(baseUrl: string, model: string, apiKey: string, fetcher: typeof fetch = fetch): Model {
  return {
    source: "live",
    async write({ goal, table, rules, findings, previous }) {
      const res = await fetcher(`${baseUrl.replace(/\/$/, "")}/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", ...(apiKey ? { authorization: `Bearer ${apiKey}` } : {}) },
        body: JSON.stringify({
          model,
          max_tokens: 400,
          messages: [
            {
              role: "system",
              content: "Write a short plain-text summary. Use only figures from the table. State no causes.",
            },
            {
              role: "user",
              content: JSON.stringify({
                goal: goal.text,
                table,
                rules: rules.map((r) => r.id),
                previous,
                fix: findings.filter((f) => !f.passed).map((f) => f.detail),
              }),
            },
          ],
        }),
        signal: AbortSignal.timeout(20000),
      });
      if (!res.ok) throw new Error(`model endpoint answered ${res.status}`);
      const body = (await res.json()) as { choices?: { message?: { content?: string } }[] };
      const text = body.choices?.[0]?.message?.content?.trim();
      if (!text) throw new Error("model endpoint returned no text");
      return text;
    },
  };
}
