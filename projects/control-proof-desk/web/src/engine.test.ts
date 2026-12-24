import { describe, expect, it } from "vitest";
import { runTests, type Finding } from "./engine";
import { FILES, FILE_NAMES, parseAll, parseTime, type FileName, type Texts } from "./records";

const T = (s: string) => parseTime(s)!;
const NOW = "2026-12-07T08:00Z";

function texts(rows: Partial<Record<FileName, string[]>>): Texts {
  return Object.fromEntries(FILE_NAMES.map((f) => [f, [Object.keys(FILES[f].columns).join(","), ...(rows[f] ?? [])].join("\n")])) as Texts;
}
function run(rows: Partial<Record<FileName, string[]>>, now = NOW) {
  const { records, problems } = parseAll(texts(rows), T(now));
  expect(problems).toEqual([]);
  return Object.fromEntries(runTests(records, T(now)).map((c) => [c.id, c]));
}
const kinds = (fs: Finding[]) => fs.map((f) => f.kind);

const ada = "P1,Ada,ada@x.test,Ops,2020-01-01,";
const sam = "P2,Sam,sam@x.test|sam-old@x.test,Data,2020-01-01,2026-11-13T17:00Z";
const acct = (o: Partial<Record<string, string>> = {}) => {
  const d: Record<string, string> = { system: "CRM", account: "a1", owner_email: "sam@x.test", privileged: "no", client_data: "no", status: "active", granted_at: "2025-01-01", last_used_at: "", disabled_at: "", ...o } as Record<string, string>;
  return Object.keys(FILES.accounts.columns).map((c) => d[c]).join(",");
};

describe("C1 leavers lose access within 24 hours", () => {
  it("passes when access closed in time and says how many it looked at", () => {
    const c = run({ people: [ada, sam], accounts: [acct({ status: "disabled", disabled_at: "2026-11-14T16:59Z" })] }).C1;
    expect(c.verdict).toBe("works");
    expect(c.checked).toContain("1 leaver");
  });
  it("scores an open unused account 3 x 2 and with client data and admin rights 3 x 5", () => {
    expect(run({ people: [sam], accounts: [acct()] }).C1.findings[0]).toMatchObject({ kind: "open", score: 6, past: false, incident: false });
    expect(run({ people: [sam], accounts: [acct({ client_data: "yes", privileged: "yes" })] }).C1.findings[0].score).toBe(15);
  });
  it("finds the account behind an old address, in any letter case", () => {
    expect(kinds(run({ people: [sam], accounts: [acct({ owner_email: "Sam-Old@X.test" })] }).C1.findings)).toEqual(["open"]);
  });
  it("treats use after leaving as a possible incident, also when the account is closed by now", () => {
    const open = run({ people: [sam], accounts: [acct({ last_used_at: "2026-12-02T02:10Z", client_data: "yes" })] }).C1.findings[0];
    expect(open).toMatchObject({ kind: "used", incident: true, past: false, score: 20 });
    const closed = run({ people: [sam], accounts: [acct({ last_used_at: "2026-12-02T02:10Z", status: "disabled", disabled_at: "2026-12-03" })] }).C1.findings[0];
    expect(closed).toMatchObject({ kind: "used", incident: true, past: true });
  });
  it("keeps a late closure on record: the 24th hour is in time, one minute more is not", () => {
    expect(run({ people: [sam], accounts: [acct({ status: "disabled", disabled_at: "2026-11-14T17:00Z" })] }).C1.verdict).toBe("works");
    const late = run({ people: [sam], accounts: [acct({ status: "disabled", disabled_at: "2026-11-14T17:01Z" })] }).C1;
    expect(late.findings[0]).toMatchObject({ kind: "late", past: true, score: 2 });
    expect(late.verdict).toBe("past");
  });
  it("does not say that nobody used it when it was used within the first 24 hours", () => {
    const f = run({ people: [sam], accounts: [acct({ last_used_at: "2026-11-13T22:00Z" })] }).C1.findings[0];
    expect(f.why).not.toContain("no use seen");
    expect(f.facts.map((x) => x.text).join(" ")).toContain("5 hours after Sam left");
  });
  it("does not accuse somebody still inside the 24 hours, or on a bare last-day date", () => {
    const c = run({ people: ["P3,Jo,jo@x.test,Ops,2020-01-01,2026-12-06"], accounts: [acct({ owner_email: "jo@x.test", last_used_at: "2026-12-06T18:00Z" })] }).C1;
    expect(c.verdict).toBe("works");
    expect(c.notes.join(" ")).toContain("still inside the 24 hours");
  });
  it("does not count a rehired person as a leaver, but flags one address used by two people", () => {
    const back = "P2,Sam,sam@x.test,Data,2026-11-20,";
    expect(run({ people: [sam, back], accounts: [acct()] }).C1.findings).toEqual([]);
    const other = "P9,Samira,sam@x.test,Data,2026-11-20,";
    expect(kinds(run({ people: [sam, other], accounts: [acct()] }).C1.findings)).toEqual(["shared_address"]);
  });
  it("flags an active account that belongs to nobody in HR", () => {
    expect(kinds(run({ people: [sam], accounts: [acct({ owner_email: "ghost@x.test" })] }).C1.findings)).toEqual(["no_owner"]);
    expect(run({ people: [sam], accounts: [acct({ owner_email: "ghost@x.test", status: "disabled", disabled_at: "2026-01-02" })] }).C1.findings).toEqual([]);
  });
  it("cannot tell when there is nobody or nothing to test", () => {
    expect(run({}).C1.verdict).toBe("cannot_tell");
    const c = run({ people: [sam] }).C1;
    expect(c.verdict).toBe("cannot_tell");
    expect(c.notes.join(" ")).toContain("no account of Sam");
  });
});

describe("C2 privileged access is reviewed every quarter", () => {
  const bo = "P4,Bo,bo@x.test,IT,2020-01-01,";
  const admin = acct({ owner_email: "ada@x.test", privileged: "yes" });
  const c2 = (reviews: string[], accounts = [admin], people = [ada, bo, sam]) => run({ people, accounts, reviews }).C2;
  it("accepts a review inside the last finished quarter by somebody else", () => {
    expect(c2(["2026-09-30T23:59Z,CRM,a1,bo@x.test,keep"]).verdict).toBe("works");
  });
  it("records a missed quarter as past: it cannot be made up", () => {
    const c = c2(["2026-10-01,CRM,a1,bo@x.test,keep"]);
    expect(c.findings[0]).toMatchObject({ kind: "review_missed", past: true, score: 6 });
    expect(c.findings[0].key).toContain("2026-Q3");
    expect(c.notes.join(" ")).toContain("1 of 1");
  });
  it("does not count a review of your own access, or by somebody who had left", () => {
    expect(c2(["2026-09-01,CRM,a1,ada@x.test,keep"]).findings[0].facts.map((f) => f.text).join(" ")).toContain("own access");
    const gone = "P5,Al,al@x.test,IT,2020-01-01,2026-08-01T00:00Z";
    expect(kinds(c2(["2026-09-01,CRM,a1,al@x.test,keep"], [admin], [ada, gone]).findings)).toEqual(["review_missed"]);
  });
  it("finds a removal that was signed but not done after 7 days, unless a later review keeps it", () => {
    const no = "2026-09-22,CRM,a1,bo@x.test,remove";
    expect(c2([no]).findings[0]).toMatchObject({ kind: "removal_open", score: 9, past: false });
    expect(c2([no, "2026-10-05,CRM,a1,bo@x.test,keep"]).verdict).toBe("works");
    expect(c2([no], [acct({ owner_email: "ada@x.test", privileged: "no" })]).findings).toEqual([]);
  });
  it("does not ask for a review of an account granted during that quarter", () => {
    expect(c2([], [acct({ owner_email: "ada@x.test", privileged: "yes", granted_at: "2026-07-02" })]).findings).toEqual([]);
  });
  it("still tests an admin account that was closed after the quarter ended", () => {
    const closed = (at: string) => acct({ owner_email: "ada@x.test", privileged: "yes", status: "disabled", disabled_at: at });
    expect(kinds(c2([], [admin.replace("a1", "a2"), closed("2026-11-01")]).findings)).toEqual(["review_missed", "review_missed"]);
    expect(kinds(c2([], [closed("2026-09-15")]).findings)).toEqual([]);
  });
  it("cannot tell without any privileged account", () => {
    expect(c2([], [acct({ owner_email: "ada@x.test" })]).verdict).toBe("cannot_tell");
  });
});

const bot = (o: Partial<Record<string, string>> = {}) => {
  const d: Record<string, string> = { agent: "bot", owner_email: "ada@x.test", approved_tools: "read|write", client_data: "yes", changed_at: "2026-06-01", impact_assessed_at: "2026-06-02", status: "on", stop_limit_minutes: "5", ...o } as Record<string, string>;
  return Object.keys(FILES.agents.columns).map((c) => d[c]).join(",");
};
const act = (at: string, tool = "read", agent = "bot", client = "yes") => `${at},${agent},action,${tool},${client}`;
const stop = (at: string) => `${at},bot,stop,,no`;
const start = (at: string) => `${at},bot,start,,no`;

describe("AI agents", () => {
  it("C3 finds an agent nobody registered and one whose owner has left", () => {
    const c = run({ people: [ada, sam], agents: [bot({ owner_email: "sam@x.test" })], log: [act("2026-12-01"), act("2026-12-02", "scrape", "shadow")] }).C3;
    expect(c.findings.map((f) => [f.kind, f.score])).toEqual([["unlisted", 16], ["owner_gone", 12]]);
  });
  it("C3 finds an agent listed as off that still acts", () => {
    const c = run({ people: [ada], agents: [bot({ status: "off", changed_at: "2026-12-01" })], log: [act("2026-12-03")] }).C3;
    expect(kinds(c.findings)).toEqual(["off_but_acting"]);
  });
  it("C4 finds a tool that was not approved, and counts from the last change on", () => {
    const log = [act("2026-05-30", "email"), act("2026-06-03", "email"), act("2026-06-04", "email")];
    const c = run({ people: [ada], agents: [bot()], log }).C4;
    expect(c.findings).toHaveLength(1);
    expect(c.findings[0]).toMatchObject({ kind: "tool", score: 16 });
    expect(c.findings[0].facts[0].text).toContain("2 times");
  });
  it("C4 cannot tell for an agent that leaves no trace in the log", () => {
    expect(run({ people: [ada], agents: [bot()], log: [act("2026-12-01", "read", "other")] }).C4.verdict).toBe("cannot_tell");
  });
  it("C4 cannot tell while an agent without an approved list is at work, and says how many actions it compared", () => {
    const c = run({ people: [ada], agents: [bot()], log: [act("2026-05-01"), act("2026-12-01"), act("2026-12-02", "read", "shadow")] }).C4;
    expect(c.verdict).toBe("cannot_tell");
    expect(c.checked).toBe("1 of 3 logged actions compared");
    expect(c.notes.join(" ")).toContain("shadow is not in the inventory");
    expect(c.notes.join(" ")).toContain("1 action is older than the last change of its agent");
  });
  it("C5 finds an assessment that is missing or older than the last change", () => {
    const at = (d: string) => run({ people: [ada], agents: [bot({ changed_at: "2026-11-20", impact_assessed_at: d })] }).C5;
    expect(at("").findings[0]).toMatchObject({ kind: "no_assessment", score: 12 });
    expect(at("2026-11-19").findings[0]).toMatchObject({ kind: "old_assessment", score: 8 });
    expect(at("2026-11-20").verdict).toBe("works");
  });
  it("C6 finds work done after the stop, and lets the limit itself pass", () => {
    const t = (...a: string[]) => run({ people: [ada], agents: [bot()], log: a.map((m) => act(`2026-11-24T${m}Z`)).concat([stop("2026-11-24T10:00Z"), start("2026-11-24T10:40Z"), act("2026-11-24T11:00Z")]) }).C6;
    expect(t("10:05").verdict).toBe("works");
    const c = t("10:02", "10:11", "10:34");
    expect(c.findings[0]).toMatchObject({ kind: "kept_running", score: 16 });
    expect(c.findings[0].facts.map((f) => f.text).join(" ")).toContain("34 minutes");
  });
  it("C6 judges the latest stop only, and wants one in the last 180 days", () => {
    const bad = [stop("2026-11-01T10:00Z"), act("2026-11-01T10:30Z"), start("2026-11-01T11:00Z")];
    expect(run({ people: [ada], agents: [bot()], log: [...bad, stop("2026-12-01T10:00Z")] }).C6.verdict).toBe("works");
    expect(kinds(run({ people: [ada], agents: [bot()], log: [act("2026-12-01")] }).C6.findings)).toEqual(["never_stopped"]);
    expect(kinds(run({ people: [ada], agents: [bot()], log: [stop("2026-06-09T00:00Z")] }).C6.findings)).toEqual(["old_stop"]);
  });
});

describe("size", () => {
  it("tests 20,000 accounts, reviews and tickets without freezing the page", () => {
    const n = 19990, ids = Array.from({ length: n }, (_, i) => i);
    const rows = { people: [ada, sam], accounts: ids.map((i) => acct({ account: `a${i}`, privileged: "yes" })), reviews: ids.map((i) => `2026-09-01,CRM,a${i},ada@x.test,keep`),
      tickets: ids.map((i) => `T${i},CRM/a${i},Close,2026-11-14`), log: ids.map(() => act("2026-12-01")) };
    const before = Date.now();
    expect(run(rows).C1.findings).toHaveLength(n);
    expect(Date.now() - before).toBeLessThan(5000);
  }, 120000);
});

describe("records", () => {
  const problems = (rows: Partial<Record<FileName, string[]>>) => parseAll(texts(rows), T(NOW)).problems.map((p) => `${p.file}:${p.line} ${p.text}`);
  it("names the file, the line and the fault instead of guessing", () => {
    expect(problems({ accounts: [acct({ status: "enabled" })] })[0]).toBe('accounts:2 status is "enabled". Use active or disabled.');
    expect(problems({ accounts: [acct({ status: "disabled" })] })[0]).toContain("disabled_at is empty");
    expect(problems({ accounts: [acct(), acct()] })[0]).toContain("already on line 2");
    expect(problems({ accounts: [acct({ last_used_at: "2026-12-08" })] })[0]).toContain("later than the export time");
    expect(problems({ people: ["P1,Ada,ada@x.test,Ops,2026-02-30,"] })[0]).toContain("Use a date like");
    expect(problems({ people: ['P1,"Ada,ada@x.test'] })[0]).toContain("never closed");
  });
  it("needs every column but takes them in any order, with quotes, tabs or semicolons", () => {
    const t = texts({});
    t.people = 'left_at;joined_at;team;emails;name;person_id\n;2020-01-01;Ops;ada@x.test;"Ada; Lee";P1';
    const { records, problems: p } = parseAll(t, T(NOW));
    expect(p).toEqual([]);
    expect(records.people[0].v.name).toBe("Ada; Lee");
    t.people = "name\nAda";
    expect(parseAll(t, T(NOW)).problems[0].text).toContain("Missing columns: person_id");
    t.people = "";
    expect(parseAll(t, T(NOW)).problems[0].text).toContain("empty");
  });
  it("reads zones and refuses impossible times", () => {
    expect(parseTime("2026-12-04T17:00-08:00")).toBe(Date.UTC(2026, 11, 5, 1));
    expect(parseTime("2026-12-04 25:00")).toBeNull();
    expect(parseTime("4/12/2026")).toBeNull();
    expect(parseTime("2026-11-13", true)).toBe(Date.UTC(2026, 10, 13, 23, 59));
  });
});
