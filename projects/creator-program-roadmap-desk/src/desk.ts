import { DatabaseSync } from "node:sqlite";
import { ACCOUNTS, PROBLEMS, type CallType, type Kind } from "./seed";

export const CAPACITY_WEEKS = 12;
export const CALL_TYPES: CallType[] = ["weekly", "onboarding", "churn", "sales"];
export type Verdict = "Possible 10x" | "Loud, not lived" | "Table stakes" | "Worth fixing";
export type Choice = "ship" | "not now" | "open";

export class Refused extends Error {
  constructor(message: string, readonly status = 400) {
    super(message);
  }
}

const SCHEMA = `
CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, arr INTEGER NOT NULL, status TEXT NOT NULL);
CREATE TABLE problems (id INTEGER PRIMARY KEY, area TEXT NOT NULL, title TEXT NOT NULL, workaround TEXT NOT NULL, rivals TEXT NOT NULL,
  weeks INTEGER NOT NULL, choice TEXT NOT NULL DEFAULT 'open', reason TEXT NOT NULL DEFAULT '');
CREATE TABLE calls (id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts, problem_id INTEGER NOT NULL REFERENCES problems,
  type TEXT NOT NULL, quote TEXT NOT NULL);
CREATE TABLE asks (account_id INTEGER NOT NULL, problem_id INTEGER NOT NULL, PRIMARY KEY (account_id, problem_id));
CREATE TABLE workarounds (account_id INTEGER NOT NULL, problem_id INTEGER NOT NULL, hours REAL NOT NULL, PRIMARY KEY (account_id, problem_id));
`;

const EVIDENCE = `
WITH seg AS (SELECT * FROM accounts WHERE :kind = 'all' OR kind = :kind)
SELECT p.*,
  (SELECT COUNT(*) FROM asks a JOIN seg s ON s.id = a.account_id WHERE a.problem_id = p.id) AS asked,
  (SELECT COUNT(*) FROM workarounds w JOIN seg s ON s.id = w.account_id WHERE w.problem_id = p.id) AS doing,
  (SELECT COUNT(*) FROM asks a JOIN seg s ON s.id = a.account_id JOIN workarounds w USING (account_id, problem_id)
     WHERE a.problem_id = p.id) AS askedAndDoing,
  (SELECT COALESCE(SUM(w.hours), 0) FROM workarounds w JOIN seg s ON s.id = w.account_id WHERE w.problem_id = p.id) AS hours,
  (SELECT COALESCE(SUM(s.arr), 0) FROM seg s WHERE s.status IN ('renewing', 'churned', 'lost deal')
     AND s.id IN (SELECT account_id FROM asks WHERE problem_id = p.id)) AS atRisk
FROM problems p`;

interface Row {
  id: number; area: string; title: string; workaround: string; rivals: string; weeks: number; choice: Choice; reason: string;
  asked: number; doing: number; askedAndDoing: number; hours: number; atRisk: number;
}
export interface Problem extends Row { verdict: Verdict; why: string; score: number }

export function judge(r: Pick<Row, "asked" | "doing" | "askedAndDoing" | "rivals" | "hours">): { verdict: Verdict; why: string } {
  if (r.asked >= 3 && r.askedAndDoing / r.asked < 0.4)
    return { verdict: "Loud, not lived", why: `${r.asked} accounts asked, but only ${r.askedAndDoing} of them spend time working around it.` };
  if (r.rivals === "none" && r.hours >= 10)
    return { verdict: "Possible 10x", why: `No rival tool does this and accounts lose ${r.hours} hours a week doing it by hand.` };
  if (r.rivals === "most")
    return { verdict: "Table stakes", why: "Most rival tools already have it, so building it only draws level." };
  return { verdict: "Worth fixing", why: `${r.doing} accounts work around it today.` };
}

// Hours a week saved plus thousands of dollars at risk, per engineer-week.
export const scoreOf = (hours: number, atRisk: number, weeks: number): number => Math.round(((hours + atRisk / 1000) / weeks) * 10) / 10;

export class Desk {
  private db!: DatabaseSync;

  constructor() {
    this.reset();
  }

  reset(): void {
    this.db?.close();
    this.db = new DatabaseSync(":memory:");
    this.db.exec(SCHEMA);
    const account = this.db.prepare("INSERT INTO accounts (name, kind, arr, status) VALUES (?, ?, ?, ?)");
    for (const a of ACCOUNTS) account.run(...a);
    const problem = this.db.prepare("INSERT INTO problems (area, title, workaround, rivals, weeks) VALUES (?, ?, ?, ?, ?)");
    const ask = this.db.prepare("INSERT OR IGNORE INTO asks VALUES (?, ?)");
    const work = this.db.prepare("INSERT INTO workarounds VALUES (?, ?, ?)");
    const call = this.db.prepare("INSERT INTO calls (account_id, problem_id, type, quote) VALUES (?, ?, ?, ?)");
    PROBLEMS.forEach((p, i) => {
      problem.run(p.area, p.title, p.workaround, p.rivals, p.weeks);
      for (const a of p.askers) ask.run(a, i + 1);
      for (const a of p.doers) work.run(a, i + 1, p.hours);
      for (const [a, type, quote] of p.quotes) call.run(a, i + 1, type, quote);
    });
  }

  problems(kind: Kind | "all" = "all"): Problem[] {
    const rows = this.db.prepare(EVIDENCE).all({ kind }) as unknown as Row[];
    return rows
      .map((r) => ({ ...r, ...judge(r), score: scoreOf(r.hours, r.atRisk, r.weeks) }))
      .sort((a, b) => Number(a.verdict === "Loud, not lived") - Number(b.verdict === "Loud, not lived") || b.score - a.score);
  }

  private problem(id: number): Problem {
    const found = this.problems().find((p) => p.id === id);
    if (!found) throw new Refused("No such problem.", 404);
    return found;
  }

  detail(id: number) {
    const problem = this.problem(id);
    const calls = this.db
      .prepare("SELECT c.id, c.type, c.quote, a.name AS account, a.kind, a.status FROM calls c JOIN accounts a ON a.id = c.account_id WHERE c.problem_id = ? ORDER BY c.id DESC")
      .all(id) as unknown as { id: number; type: string; quote: string; account: string; kind: Kind; status: string }[];
    const askers = this.db
      .prepare("SELECT a.name FROM asks k JOIN accounts a ON a.id = k.account_id WHERE k.problem_id = ? ORDER BY a.arr DESC, a.name")
      .all(id) as unknown as { name: string }[];
    return { problem, calls, note: note(problem, askers.map((a) => a.name)) };
  }

  accounts() {
    return this.db.prepare("SELECT id, name, kind, status FROM accounts ORDER BY name").all() as unknown as
      { id: number; name: string; kind: Kind; status: string }[];
  }

  plan() {
    const all = this.problems();
    const shipping = all.filter((p) => p.choice === "ship");
    return {
      capacity: CAPACITY_WEEKS,
      used: shipping.reduce((n, p) => n + p.weeks, 0),
      shipping,
      refused: all.filter((p) => p.choice === "not now"),
      open: all.filter((p) => p.choice === "open").length,
    };
  }

  decide(id: number, choice: unknown, reason: unknown): void {
    if (choice !== "ship" && choice !== "not now" && choice !== "open") throw new Refused("Choose ship, not now or open.");
    const p = this.problem(id);
    const text = typeof reason === "string" ? reason.trim().slice(0, 300) : "";
    if (choice === "not now" && text.length < 15) throw new Refused("Write the reason for saying no (15 characters or more). Customers who asked will read it.");
    if (choice === "ship") {
      if (p.verdict === "Loud, not lived" && text.length < 15)
        throw new Refused("Usage does not back this request. Write why it should ship anyway (15 characters or more).");
      const used = this.plan().used - (p.choice === "ship" ? p.weeks : 0);
      if (used + p.weeks > CAPACITY_WEEKS)
        throw new Refused(`Over capacity: this needs ${p.weeks} engineer-weeks and ${CAPACITY_WEEKS - used} are left. Take something off the cycle first.`, 409);
    }
    this.db.prepare("UPDATE problems SET choice = ?, reason = ? WHERE id = ?").run(choice, choice === "open" ? "" : text, id);
  }

  logCall(accountId: unknown, problemId: unknown, type: unknown, quote: unknown): void {
    const text = typeof quote === "string" ? quote.trim().slice(0, 300) : "";
    if (!CALL_TYPES.includes(type as CallType)) throw new Refused("Pick the kind of call.");
    if (text.length < 5) throw new Refused("Write what the customer said.");
    if (!this.accounts().some((a) => a.id === accountId)) throw new Refused("Pick an account.");
    this.problem(problemId as number);
    const count = this.db.prepare("SELECT COUNT(*) AS n FROM calls").get() as { n: number };
    if (count.n >= 500) throw new Refused("The call log is full. Reset the sample data.", 409);
    this.db.prepare("INSERT INTO calls (account_id, problem_id, type, quote) VALUES (?, ?, ?, ?)").run(accountId as number, problemId as number, type as string, text);
    this.db.prepare("INSERT OR IGNORE INTO asks VALUES (?, ?)").run(accountId as number, problemId as number);
  }
}

export function note(p: Problem, askers: string[]): string {
  if (p.choice === "open") return "";
  const to = `To: ${askers.join(", ") || "no account has asked yet"}`;
  const title = p.title.charAt(0).toLowerCase() + p.title.slice(1);
  if (p.choice === "ship")
    return `${to}\n\nYou told us about this, so we are building it: ${title}. Today it means ${p.workaround.charAt(0).toLowerCase() + p.workaround.slice(1)}. We would like you to try the first version before it goes to everyone.`;
  return `${to}\n\nWe are not building this now: ${title}. ${p.reason.replace(/\.?$/, ".")} If that changes what you can do with us, tell us on our next call.`;
}
