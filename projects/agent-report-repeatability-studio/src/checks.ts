import type { CheckResult, Rule, Table } from "./types.js";

export const RULES: Record<Rule["id"], string> = {
  "total-first": "Lead with the total",
  "show-change": "Show the change vs Q2 on every line",
  "name-leader": "Name the largest item",
  "no-hype": "No hype words",
};

export const NUMBER = /(?<![A-Za-z\d.])\$?\d+(?:,\d{3})*(?:\.\d+)?%?/g;
const HYPE = /\b(impressive|incredible|amazing|dramatic|stellar|huge|massive)\b/i;
const CAUSE = /\b(because|due to|driven by|thanks to|caused by|as a result of)\b/i;

export const sentencesOf = (text: string): string[] => text.split(/(?<=[.!?])\s+/).filter(Boolean);

export const parseNumber = (token: string): number => Number(token.replace(/[$,%]/g, ""));

/** Every figure in the prose must be a cell of the table; a row's sentence may only quote that row. */
function untraced(text: string, table: Table): string[] {
  const rows = [...table.rows, table.total];
  const bad: string[] = [];
  for (const sentence of sentencesOf(text)) {
    const named = table.rows.filter((r) => sentence.includes(r.name));
    const scope = named.length ? named : rows;
    const allowed = new Set(scope.flatMap((r) => [r.current, r.previous, Math.abs(r.changePct)]));
    if (!named.length) allowed.add(table.rows.length);
    for (const token of sentence.match(NUMBER) ?? []) {
      if (!allowed.has(parseNumber(token))) bad.push(token);
    }
  }
  return bad;
}

export function check(text: string, table: Table, rules: Rule[]): CheckResult[] {
  const sentences = sentencesOf(text);
  const result = (id: string, label: string, problem: string): CheckResult => ({
    id,
    label,
    passed: !problem,
    detail: problem || "ok",
  });
  const bad = untraced(text, table);
  const missing = table.rows.filter((r) => !text.includes(r.name)).map((r) => r.name);
  const results = [
    result("numbers", "Every figure traces to the table", bad.length ? `not in the table: ${bad.join(", ")}` : ""),
    result("coverage", "Every row is covered", missing.length ? `left out: ${missing.join(", ")}` : ""),
    result("causes", "No cause the data cannot show", CAUSE.test(text) ? `claims a cause: "${text.match(CAUSE)![0]}"` : ""),
  ];
  for (const rule of rules) {
    let problem = "";
    if (rule.id === "total-first" && !sentences[0]?.match(NUMBER)?.some((t) => parseNumber(t) === table.total.current)) {
      problem = "the first sentence does not give the total";
    }
    if (rule.id === "show-change") {
      const without = table.rows.filter(
        (r) => !sentences.some((s) => s.includes(r.name) && s.includes(`${Math.abs(r.changePct)}%`)),
      );
      if (without.length) problem = `no change shown for: ${without.map((r) => r.name).join(", ")}`;
    }
    if (rule.id === "name-leader") {
      const leader = table.rows[0]?.name;
      if (leader && !sentences.some((s) => s.includes(leader) && /\b(largest|top|leads|led)\b/i.test(s))) {
        problem = `does not say ${leader} is the largest`;
      }
    }
    if (rule.id === "no-hype" && HYPE.test(text)) problem = `uses "${text.match(HYPE)![0]}"`;
    results.push(result(rule.id, `Your rule: ${RULES[rule.id]}`, problem));
  }
  return results;
}
