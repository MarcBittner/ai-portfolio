export interface Filters {
  party: number;
  area: string | null;
  cuisine: string | null;
  maxPrice: number | null;
  quiet: boolean | null;
  after: number | null;
}
export const AREA_NAMES = ["West Village", "East Village", "SoHo", "Williamsburg", "Midtown"];
export const CUISINES = ["italian", "japanese", "mexican", "american", "indian", "french", "seafood", "vegetarian"];
const WORDS: Record<string, number> = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6 };

export function clock(text: string): number | null {
  const m = /\b(?:after|from|around|at)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/i.exec(text);
  if (!m) return null;
  let h = Number(m[1]);
  if (m[3]?.toLowerCase() === "am") h %= 12;
  else if (h < 12) h += 12;
  return h < 24 ? h * 60 + Number(m[2] ?? 0) : null;
}

export function byRules(text: string): Filters {
  const t = text.toLowerCase();
  const num = "(\\d|one|two|three|four|five|six)";
  const party = new RegExp(`(?:for|party of|table of)\\s+${num}\\b|\\b${num}\\s+(?:people|of us|guests)`).exec(t);
  const who = party?.[1] ?? party?.[2];
  const dollars = /under\s+\$(\d+)/.exec(t);
  return {
    party: who ? WORDS[who] ?? Number(who) : 2,
    area: AREA_NAMES.find((a) => t.includes(a.toLowerCase())) ?? null,
    cuisine: CUISINES.find((c) => t.includes(c)) ?? (t.includes("sushi") ? "japanese" : t.includes("tacos") ? "mexican" : null),
    maxPrice: dollars ? priceLevel(Number(dollars[1])) : /\b(cheap|inexpensive)\b/.test(t) ? 2 : null,
    quiet: /\b(quiet|calm|talk|intimate)\b/.test(t) ? true : /\b(lively|buzzy|loud)\b/.test(t) ? false : null,
    after: clock(t),
  };
}

export const priceLevel = (perHead: number) => (perHead < 30 ? 1 : perHead < 70 ? 2 : perHead < 130 ? 3 : 4);

export function asFilters(p: Record<string, unknown>): Filters {
  const int = (v: unknown) => (Number.isInteger(v) ? (v as number) : null);
  return {
    party: int(p.party) ?? 2,
    area: AREA_NAMES.find((a) => a === p.area) ?? null,
    cuisine: CUISINES.find((c) => c === p.cuisine) ?? null,
    maxPrice: int(p.maxPrice),
    quiet: typeof p.quiet === "boolean" ? p.quiet : null,
    after: int(p.after),
  };
}

/* The model only proposes. A value the sentence does not support is replaced by the rule reading. */
export function checked(proposal: unknown, text: string): Filters {
  const rules = byRules(text);
  if (!proposal || typeof proposal !== "object") throw new Error("not an object");
  const p = proposal as Record<string, unknown>;
  return {
    party: rules.party,
    area: rules.area ?? (AREA_NAMES.find((a) => a === p.area && text.toLowerCase().includes(a.split(" ")[0].toLowerCase())) ?? null),
    cuisine: rules.cuisine ?? (CUISINES.find((c) => c === p.cuisine) ?? null),
    maxPrice: rules.maxPrice,
    quiet: rules.quiet ?? (typeof p.quiet === "boolean" ? p.quiet : null),
    after: rules.after,
  };
}

export async function understand(text: string, url = process.env.LLM_GATEWAY_URL): Promise<{ filters: Filters; by: "model" | "rules" }> {
  if (url) {
    try {
      const res = await fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: AbortSignal.timeout(9000),
        body: JSON.stringify({
          model: "auto",
          temperature: 0,
          max_tokens: 80,
          messages: [
            {
              role: "system",
              content: `Turn a dinner request into JSON with keys area (one of ${AREA_NAMES.join(", ")}, or null), cuisine (one of ${CUISINES.join(", ")}, or null) and quiet (true, false or null). Use null unless the request says or clearly implies it. JSON only.`,
            },
            { role: "user", content: text },
          ],
        }),
      });
      if (!res.ok) throw new Error(`model ${res.status}`);
      const body = (await res.json()) as { choices: { message: { content: string } }[] };
      const json = /\{[\s\S]*\}/.exec(body.choices[0].message.content);
      return { filters: checked(JSON.parse(json![0]), text), by: "model" };
    } catch {
      // Search keeps working when the model is down or answers badly.
    }
  }
  return { filters: byRules(text), by: "rules" };
}
