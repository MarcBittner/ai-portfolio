// The rules, with no database and no model: what a reading means, what code can check in it,
// how claims become one table, and which reader may have which kind of page.
export const LARGE = "large-v1";
export const SMALL_NOW = "small-v1";
export const SMALL_NEW = "small-v2";

export interface ReaderSpec { label: string; model: string; prompt: string; trim: boolean; usdPerMillionIn: number; usdPerMillionOut: number }
// List prices read on 1 January 2027; the small model's price holds for prompts up to 100,000 tokens.
export const READERS: Record<string, ReaderSpec> = {
  [LARGE]: { label: "Claude Opus 5.6 (large)", model: "claude-opus-5-6", prompt: "reader-v1.txt", trim: false, usdPerMillionIn: 4, usdPerMillionOut: 20 },
  [SMALL_NOW]: { label: "Claude Haiku 5.5 (small), instructions v1", model: "claude-haiku-5-5", prompt: "reader-v1.txt", trim: false, usdPerMillionIn: 0.1, usdPerMillionOut: 0.5 },
  [SMALL_NEW]: { label: "Claude Haiku 5.5 (small), instructions v2", model: "claude-haiku-5-5", prompt: "reader-v2.txt", trim: true, usdPerMillionIn: 0.1, usdPerMillionOut: 0.5 },
};

export const cents = (reader: string, tokensIn: number, tokensOut: number) =>
  (tokensIn * READERS[reader].usdPerMillionIn + tokensOut * READERS[reader].usdPerMillionOut) / 10_000;

export interface ReadClaim {
  claim: string; line: number; loss_date: string; status: "open" | "closed" | "reopened";
  paid: number | null; expense_paid: number | null; reserve: number | null; incurred: number | null; recovery: number | null;
  unreadable: string[];
}
export interface Reading { valuation_date: string; claims: ReadClaim[] }
export interface Claim { claim: string; line: number; date: string; status: string; paid: number; held: number | null }

const DATE = /^\d{4}-\d{2}-\d{2}$/;

export function parseReading(answer: string): Reading {
  const data = JSON.parse(answer.replace(/^\s*```(?:json)?|```\s*$/g, "").trim());
  if (!DATE.test(data?.valuation_date) || !Array.isArray(data.claims)) throw new Error("not a reading of a page");
  const num = (v: unknown) => {
    if (v === null || v === undefined) return null;
    if (typeof v !== "number" || !Number.isFinite(v)) throw new Error("a figure that is not a number");
    return v;
  };
  return {
    valuation_date: data.valuation_date,
    claims: data.claims.map((c: any): ReadClaim => {
      if (typeof c.claim !== "string" || !DATE.test(c.loss_date) || !["open", "closed", "reopened"].includes(c.status)) throw new Error("a claim without id, date or status");
      return {
        claim: c.claim.slice(0, 20), line: Number(c.line) || 0, loss_date: c.loss_date, status: c.status,
        paid: num(c.paid), expense_paid: num(c.expense_paid), reserve: num(c.reserve), incurred: num(c.incurred), recovery: num(c.recovery),
        unreadable: Array.isArray(c.unreadable) ? c.unreadable.map(String) : [],
      };
    }),
  };
}

// The model only copies. The arithmetic is here.
export function deriveClaims(reading: Reading): Claim[] {
  return reading.claims.map((c) => {
    const gross = (c.paid ?? 0) + (c.expense_paid ?? 0);
    const held = c.unreadable.includes("reserve") ? null : (c.reserve ?? (c.incurred === null ? null : c.incurred - gross));
    return { claim: c.claim, line: c.line, date: c.loss_date, status: c.status, paid: gross - Math.abs(c.recovery ?? 0), held };
  });
}

const CLAIM_ID = /^\s*([A-Z]{2}-\d[\d-]*)/;

export interface Line { n: number; text: string }

// A claim's own lines: from the line with its id to the next claim, a blank line or the totals.
export function blocks(text: string): Map<string, Line[]> {
  const found = new Map<string, Line[]>();
  let current: Line[] | undefined;
  text.split("\n").forEach((line, i) => {
    const id = CLAIM_ID.exec(line)?.[1];
    if (id) found.set(id, (current = []));
    else if (!line.trim() || /^(TOTALS|ST:|\d+ claim)/.test(line)) current = undefined;
    current?.push({ n: i + 1, text: line });
  });
  return found;
}

const money = (n: number) => n.toLocaleString("en-US");

export function checkReading(text: string, reading: Reading): string[] {
  const onPage = blocks(text);
  const problems: string[] = [];
  const seen = new Set<string>();
  for (const c of reading.claims) {
    const block = onPage.get(c.claim);
    if (!block) {
      problems.push(`${c.claim} is not on the page`);
      continue;
    }
    if (seen.has(c.claim)) problems.push(`${c.claim} is listed twice`);
    seen.add(c.claim);
    if (!block.some((l) => l.n === c.line)) problems.push(`${c.claim}: line ${c.line} is not its line`);
    const body = block.map((l) => l.text).join(" ");
    const figures = new Set((body.match(/\d[\d,]*/g) ?? []).map((f) => Number(f.replaceAll(",", ""))));
    for (const v of [c.paid, c.expense_paid, c.reserve, c.incurred, c.recovery]) {
      if (v !== null && v !== 0 && !figures.has(Math.abs(v))) problems.push(`${c.claim}: ${money(Math.abs(v))} is not on its lines`);
    }
    if (body.includes("#") && !c.unreadable.length) problems.push(`${c.claim}: a figure on the page is unreadable and the answer does not say so`);
  }
  for (const id of onPage.keys()) if (!seen.has(id)) problems.push(`${id} is on the page and missing from the answer`);
  return problems;
}

export interface PageFacts { page: string; kind: string; insurer: string; text: string; reading: Reading }
export interface TableClaim {
  claim: string; status: string; paid: number; held: number | null; byPerson: boolean;
  page: string; line: number; valued: string; block: Line[]; older: { page: string; valued: string }[];
}
export interface Row {
  year: number; insurer: string; claims: TableClaim[]; statement?: { page: string; line: number; text: string };
  paid: number; held: number; total: number; waiting: number; lines: { page: string; line: number }[];
}
export interface Sum { claims: number; paid: number; held: number; total: number; waiting: number }
export interface Table { rows: Row[]; total: Sum; waiting: { claim: string; page: string; line: number; year: number; insurer: string }[] }

export function mergeTable(pages: PageFacts[], reviews: Record<string, number>): Table {
  const claims = new Map<string, TableClaim & { insurer: string; year: number }>();
  const statements: { year: number; insurer: string; page: string; line: number; text: string }[] = [];
  for (const p of pages) {
    const own = blocks(p.text);
    const valued = p.reading.valuation_date;
    for (const c of deriveClaims(p.reading)) {
      const key = `${p.insurer}|${c.claim}`;
      const before = claims.get(key);
      const seen = { page: p.page, valued };
      // The same claim in two lists: the later valuation counts, whatever order the pages come in.
      if (before && before.valued > valued) {
        before.older.push(seen);
        continue;
      }
      const byPerson = c.held === null && Object.hasOwn(reviews, c.claim);
      claims.set(key, {
        claim: c.claim, status: c.status, paid: c.paid, held: byPerson ? reviews[c.claim] : c.held, byPerson,
        page: p.page, line: c.line, valued, block: own.get(c.claim) ?? [],
        older: before ? [...before.older, { page: before.page, valued: before.valued }] : [],
        insurer: p.insurer, year: Number(c.date.slice(0, 4)),
      });
    }
    if (!p.reading.claims.length && own.size === 0) {
      const lines = p.text.split("\n");
      const at = lines.findIndex((l) => /no (claims|record of any loss|losses)|nil claims/i.test(l));
      const years = new Set(lines.filter((l) => /term|year|period|pol yr/i.test(l)).flatMap((l) => l.match(/\b20\d\d\b/g) ?? []));
      if (at >= 0) for (const y of years) statements.push({ year: Number(y), insurer: p.insurer, page: p.page, line: at + 1, text: lines[at] });
    }
  }
  const keys = new Set([...claims.values(), ...statements].map((x) => `${x.year}|${x.insurer}`));
  const rows = [...keys].sort().map((key): Row => {
    const [year, insurer] = [Number(key.split("|")[0]), key.split("|")[1]];
    const mine = [...claims.values()].filter((c) => c.year === year && c.insurer === insurer).sort((a, b) => a.claim.localeCompare(b.claim));
    const statement = mine.length ? undefined : statements.find((s) => s.year === year && s.insurer === insurer);
    const paid = mine.reduce((n, c) => n + c.paid, 0);
    const held = mine.reduce((n, c) => n + (c.held ?? 0), 0);
    return {
      year, insurer, paid, held, total: paid + held, waiting: mine.filter((c) => c.held === null).length,
      claims: mine.map(({ insurer: _, year: __, ...c }) => c),
      statement: statement && { page: statement.page, line: statement.line, text: statement.text },
      lines: statement ? [statement] : mine.map((c) => ({ page: c.page, line: c.line })),
    };
  });
  const sum = (f: (r: Row) => number) => rows.reduce((n, r) => n + f(r), 0);
  return {
    rows,
    total: { claims: sum((r) => r.claims.length), paid: sum((r) => r.paid), held: sum((r) => r.held), total: sum((r) => r.total), waiting: sum((r) => r.waiting) },
    waiting: rows.flatMap((r) => r.claims.filter((c) => c.held === null).map((c) => ({ claim: c.claim, page: c.page, line: c.line, year: r.year, insurer: r.insurer }))),
  };
}

export interface Difference { year: number; insurer: string; field: "claims" | "paid" | "held"; got: number; right: number }

export function differences(got: Table, right: Table): Difference[] {
  const key = (r: Row) => `${r.year}|${r.insurer}`;
  const g = new Map(got.rows.map((r) => [key(r), r]));
  const w = new Map(right.rows.map((r) => [key(r), r]));
  return [...new Set([...g.keys(), ...w.keys()])].flatMap((k) => {
    const [year, insurer] = [Number(k.split("|")[0]), k.split("|")[1]];
    const values = (r?: Row) => ({ claims: r?.claims.length ?? 0, paid: r?.paid ?? 0, held: r?.held ?? 0 });
    const [a, b] = [values(g.get(k)), values(w.get(k))];
    return (["claims", "paid", "held"] as const).filter((f) => a[f] !== b[f]).map((field) => ({ year, insurer, field, got: a[field], right: b[field] }));
  });
}

export interface TestPage { id: string; kind: string; text: string; truth: { valued: string; claims: { claim: string; date: string; status: string; paid: number; held: number | null }[] } }
export interface Score { kinds: Record<string, { right: number; total: number; wrong: string[] }>; rightValues: number; wrongValues: number }

const FIELDS = ["date", "status", "paid", "held"] as const;

// A page is right only when every value on it is right and no claim is missing or added.
export function scoreReader(tests: TestPage[], answers: Record<string, { answer: string }>): Score {
  const score: Score = { kinds: {}, rightValues: 0, wrongValues: 0 };
  for (const p of tests) {
    const kind = (score.kinds[p.kind] ??= { right: 0, total: 0, wrong: [] });
    let claims: Claim[] = [];
    let valued = "";
    try {
      const reading = parseReading(answers[p.id].answer);
      [claims, valued] = [deriveClaims(reading), reading.valuation_date];
    } catch {
      // An answer that cannot be parsed gets every value of the page wrong.
    }
    let wrong = valued === p.truth.valued ? 0 : 1;
    let right = 1 - wrong;
    for (const t of p.truth.claims) {
      const g = claims.find((c) => c.claim === t.claim);
      for (const f of FIELDS) g && g[f] === t[f] ? right++ : wrong++;
    }
    wrong += claims.filter((c) => !p.truth.claims.some((t) => t.claim === c.claim)).length;
    score.rightValues += right;
    score.wrongValues += wrong;
    kind.total++;
    if (wrong) kind.wrong.push(p.id);
    else kind.right++;
  }
  return score;
}

export const points = (k: { right: number; total: number }) => Math.round((100 * k.right) / k.total);

export interface Release { kind: string; allowed: boolean; now: number; next: number; evidence?: { page: string; line: string; what: string } }

// A new version may read a kind of page only if it gets no fewer of that kind right than the one in use.
export function releaseCheck(tests: TestPage[], now: Score, next: Score, nextAnswers: Record<string, { answer: string }>): Release[] {
  return Object.keys(now.kinds).map((kind) => {
    const release: Release = { kind, allowed: next.kinds[kind].right >= now.kinds[kind].right, now: points(now.kinds[kind]), next: points(next.kinds[kind]) };
    if (release.allowed) return release;
    for (const p of tests.filter((t) => t.kind === kind && next.kinds[kind].wrong.includes(t.id) && !now.kinds[kind].wrong.includes(t.id))) {
      const read = deriveClaims(parseReading(nextAnswers[p.id].answer));
      const swapped = p.truth.claims.find((t) => t.held && t.held !== t.paid && read.find((c) => c.claim === t.claim)?.paid === t.held);
      if (!swapped) continue;
      release.evidence = {
        page: p.id,
        line: blocks(p.text).get(swapped.claim)![0].text,
        what: `${swapped.claim}: ${money(swapped.held!)} is held in reserve on the page and was read as paid`,
      };
      break;
    }
    return release;
  });
}

export function route(now: Score, next: Score, release: Release[], threshold: number): Record<string, string> {
  return Object.fromEntries(release.map(({ kind, allowed }) => {
    const small = allowed ? SMALL_NEW : SMALL_NOW;
    const score = (allowed ? next : now).kinds[kind];
    return [kind, points(score) >= threshold ? small : LARGE];
  }));
}
