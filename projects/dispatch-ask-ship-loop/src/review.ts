import { Ask } from "./types";

export const RULES: Record<string, { why: string; test: (code: string) => boolean }> = {
  "no-idempotency": {
    why: "A consumer or sender that can be redelivered has no dedupe key, lock, ack or conditional write, so a retry repeats the side effect.",
    test: (c) => /(\.subscribe\(|\.send\(|\.publish\()/.test(c) && !/(\bNX\b|idempot|dedup|driver_id IS NULL|\.ack\()/i.test(c),
  },
  "unbounded-query": {
    why: "A SELECT with no LIMIT and no key lookup returns every row as the table grows.",
    test: (c) => c.split("\n").some((l) => /SELECT/.test(l) && !/LIMIT/.test(l) && !/WHERE id =/.test(l)),
  },
  "n-plus-one": {
    why: "A query inside a loop runs once per row instead of once per request.",
    test: (c) => /for \([^)]*\) \{[^}]*await[^}]*query/.test(c),
  },
  "swallowed-error": {
    why: "An empty catch hides failures, so the job looks done when it is not.",
    test: (c) => /catch\s*(\([^)]*\))?\s*\{\s*(\/\/[^\n]*)?\s*\}/.test(c),
  },
  "sql-concat": {
    why: "User input is joined into the SQL string instead of passed as a parameter.",
    test: (c) => /(SELECT|UPDATE|INSERT|DELETE)[^\n]*["']\s*\+\s*\w+/i.test(c),
  },
};

export function reviewCode(code: string): string[] {
  return Object.keys(RULES).filter((k) => RULES[k].test(code));
}

const SYSTEM = "You are a careful senior engineer reviewing AI-written TypeScript. In two short sentences, name the riskiest problem in this code and how you would fix it.";

export async function commentary(code: string, flags: string[], ai?: Ask) {
  if (!ai) return undefined;
  try {
    const r = await ai(SYSTEM, `Code:\n${code}\nRule engine flagged: ${flags.join(", ") || "nothing"}`, 90);
    return { text: r.text.replace(/\s+/g, " ").trim(), tier: r.tier, label: r.label };
  } catch (e) {
    return { text: "", tier: "", label: "", note: e instanceof Error ? e.message : String(e) };
  }
}
