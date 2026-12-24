import { describe, expect, it } from "vitest";
import { lookupByEmail } from "./lookup";
import { markPrinted, reconcile } from "./plan";
import { readFile } from "./read";
import type { Answers, Rules, Table } from "./types";

const REG = ["Confirmation #", "First Name", "Last Name", "Badge Name", "Title", "Company", "Email", "Registration Type", "Status", "Registered", "Last Modified"];
const PRINTED = ["Badge No.", "Confirmation #", "Name", "Title", "Company", "Badge Type", "Email"];
const CLIENT = ["Name", "Title", "Company", "Email", "Role"];
const RULES: Rules = { titleReprint: "client", titleFrom: "client" };

// conf, first, last, title, company, email, status, registered, changed
type R = [string, string, string, string, string, string, string?, string?, string?];
const reg = (...rows: R[]): Table => [
  REG,
  ...rows.map(([conf, first, last, title, company, email, status = "Accepted", registered = "2026-08-01 09:00", changed = registered]) => [
    conf, first, last, "", title, company, email, "Attendee", status, registered, changed,
  ]),
];
const printed = (...rows: [string, string, string, string, string][]): Table => [
  PRINTED,
  ...rows.map(([conf, name, title, company, email], i) => [String(i + 1).padStart(3, "0"), conf, name, title, company, "Attendee", email]),
];
const plan = (r: Table, p: Table = [PRINTED], c: Table = [CLIENT], answers: Answers = {}, rules = RULES) =>
  reconcile({
    registration: readFile("registration", r).rows,
    client: readFile("client", c).rows,
    printed: readFile("printed", p).rows,
    unreadable: { registration: 0, printed: 0 },
    answers,
    rules,
  });
const of = (p: ReturnType<typeof plan>, name: string) => p.people.filter((x) => x.name === name).map((x) => x.action);

const kim: R = ["A1", "Daniel", "Kim", "Partner", "Northlake", "d.kim@northlake.example"];

describe("who is the same person", () => {
  it("keeps three people apart who share an assistant's email", () => {
    const p = plan(
      reg(["A1", "Marcus", "Bell", "CEO", "Orrin", "desk@orrin.example"], ["A2", "Helen", "Stroud", "CFO", "Orrin", "desk@orrin.example"], ["A3", "Victor", "Anselm", "COO", "Orrin", "desk@orrin.example", "Cancelled", "2026-08-01 09:00", "2026-10-03 10:00"]),
      printed(["A1", "Marcus Bell", "CEO", "Orrin", "desk@orrin.example"], ["A2", "Helen Stroud", "CFO", "Orrin", "desk@orrin.example"], ["A3", "Victor Anselm", "COO", "Orrin", "desk@orrin.example"]),
    );
    expect(of(p, "Marcus Bell")).toEqual(["leave"]);
    expect(of(p, "Helen Stroud")).toEqual(["leave"]);
    expect(of(p, "Victor Anselm")).toEqual(["pull"]);
    expect(p.questions).toEqual([]);
  });

  it("joins a second registration under a private email when name, company and title agree", () => {
    const p = plan(reg(kim, ["A2", "Dan", "Kim", "Partner", "Northlake LLC", "dankim@mail.example", "Accepted", "2026-10-03 08:00"]), printed(["A1", "Daniel Kim", "Partner", "Northlake", "d.kim@northlake.example"]));
    expect(p.headcount).toBe(1);
    expect(p.people).toHaveLength(1);
    expect(p.people[0]).toMatchObject({ action: "reprint", next: { name: "Dan Kim" } });
    expect(p.people[0].pull.map((b) => b.no)).toEqual(["001"]);
    expect(p.accounts.registration).toMatchObject({ badge: 1, merged: 1 });
  });

  it("asks when the name and company agree but the title does not, and does what the answer says", () => {
    const r = reg(["A1", "Priya", "Raman", "Vice President", "Calder", "p.raman@calder.example"], ["A2", "Priya", "Raman", "Director", "Calder", "priya@mail.example", "Accepted", "2026-10-04 08:00"]);
    const b = printed(["A1", "Priya Raman", "Vice President", "Calder", "p.raman@calder.example"]);
    const p = plan(r, b);
    expect(p.questions).toHaveLength(1);
    expect(p.counts.ask).toBe(2);
    expect(p.headcount).toBe(0);
    const id = p.questions[0].id;
    const one = plan(r, b, undefined, { [id]: "same" }, { ...RULES, titleReprint: "all" });
    expect(one.people.map((x) => x.action)).toEqual(["reprint"]);
    expect(one.people[0].next?.title).toBe("Director");
    const two = plan(r, b, undefined, { [id]: "two" });
    expect(two.people.map((x) => x.action).sort()).toEqual(["leave", "new"]);
    expect(two.headcount).toBe(2);
  });

  it("keeps namesakes at two companies apart without asking", () => {
    const p = plan(reg(["A1", "David", "Lee", "Analyst", "Orrin", "d@orrin.example"], ["A2", "David", "Lee", "Counsel", "Calder", "d@calder.example"]));
    expect(p.headcount).toBe(2);
    expect(p.questions).toEqual([]);
  });

  it("asks about a new surname on the same email, and about a near spelling", () => {
    const surname = plan(reg(["A1", "Elena", "Costa", "CFO", "Orrin", "elena@orrin.example"], ["A2", "Elena", "Marchetti", "CFO", "Orrin", "elena@orrin.example"]));
    expect(surname.questions).toHaveLength(1);
    const near = plan(reg(["A1", "Marie", "Chan", "CFO", "Orrin", "desk@orrin.example"], ["A2", "Marie", "Chen", "COO", "Orrin", "desk@orrin.example"]));
    expect(near.questions).toHaveLength(1);
  });

  it("lets a third row that fits both settle the question", () => {
    const r = reg(
      ["A1", "Priya", "Raman", "Vice President", "Calder", "p.raman@calder.example"],
      ["A2", "Priya", "Raman", "Director", "Calder", "priya@mail.example"],
      ["A3", "Priya", "Raman", "Director", "Calder", "p.raman@calder.example"],
    );
    const open = plan(r);
    const ids = Object.fromEntries(open.questions.map((q) => [q.id, "two"]));
    expect(Object.keys(ids)).toHaveLength(0);
    expect(open.headcount).toBe(1);
  });
});

describe("who is coming", () => {
  const twice = (cancelledAt: string) =>
    reg(["A1", "Tom", "Becker", "Partner", "Orrin", "t@orrin.example", "Cancelled", "2026-08-01 09:00", cancelledAt], ["A2", "Tom", "Becker", "Partner", "Orrin", "t@orrin.example", "Accepted", "2026-09-10 09:00"]);

  it("reads a cancellation within a day of the second registration as tidying up", () => {
    const p = plan(twice("2026-09-10 15:00"));
    expect(p.headcount).toBe(1);
    expect(p.questions).toEqual([]);
  });

  it("asks when the cancellation came later", () => {
    const p = plan(twice("2026-10-04 15:00"));
    expect(p.questions).toHaveLength(1);
    const id = p.questions[0].id;
    expect(plan(twice("2026-10-04 15:00"), undefined, undefined, { [id]: "yes" }).headcount).toBe(1);
    expect(plan(twice("2026-10-04 15:00"), undefined, undefined, { [id]: "no" }).headcount).toBe(0);
  });

  it("asks again when the facts behind an answer changed", () => {
    const id = plan(twice("2026-10-04 15:00")).questions[0].id;
    expect(plan(twice("2026-10-05 07:00"), undefined, undefined, { [id]: "yes" }).questions).toHaveLength(1);
  });

  it("asks about a cancelled speaker the client still lists, and a listed guest without a registration", () => {
    const c: Table = [CLIENT, ["Hale, Robert", "Economist", "Orrin", "r@orrin.example", "Speaker"], ["Dr. Amara Nwosu", "Professor", "Tern Institute", "", "Speaker"]];
    const r = reg(["A1", "Robert", "Hale", "Economist", "Orrin", "r@orrin.example", "Cancelled"]);
    const b = printed(["A1", "Robert Hale", "Economist", "Orrin", "r@orrin.example"]);
    const p = plan(r, b, c);
    expect(p.questions).toHaveLength(2);
    const nwosu = p.questions.find((q) => q.title.includes("Nwosu"))!;
    const hale = p.questions.find((q) => q.title.includes("Hale"))!;
    const done = plan(r, b, c, { [nwosu.id]: "yes", [hale.id]: "no" });
    expect(of(done, "Amara Nwosu")).toEqual(["new"]);
    expect(done.people.find((x) => x.name === "Amara Nwosu")?.next?.type).toBe("Speaker");
    expect(of(done, "Robert Hale")).toEqual(["pull"]);
  });

  it("gives a waitlisted person no badge", () => {
    const p = plan(reg(["A1", "Una", "Falk", "Analyst", "Orrin", "u@orrin.example", "Waitlisted"]));
    expect(p.headcount).toBe(0);
    expect(p.accounts.registration.waitlisted).toBe(1);
  });

  it("asks about a status it does not know instead of guessing", () => {
    const p = plan(reg(["A1", "Una", "Falk", "Analyst", "Orrin", "u@orrin.example", "Tentative"]));
    expect(p.questions).toHaveLength(1);
  });
});

describe("what is reprinted", () => {
  it("follows the title rule and says what was left", () => {
    const r = reg(["A1", "Una", "Falk", "Senior Analyst", "Orrin", "u@orrin.example"]);
    const b = printed(["A1", "Una Falk", "Analyst", "Orrin", "u@orrin.example"]);
    const quiet = plan(r, b).people[0];
    expect(quiet.action).toBe("leave");
    expect(quiet.reasons.join(" ")).toContain("Senior Analyst");
    expect(plan(r, b, undefined, {}, { ...RULES, titleReprint: "all" }).people[0].action).toBe("reprint");
  });

  it("does not reprint for a legal suffix, and does for a guest who became a speaker", () => {
    const r = reg(["A1", "Una", "Falk", "Analyst", "Orrin Capital, LLC", "u@orrin.example"]);
    const b = printed(["A1", "Una Falk", "Analyst", "Orrin Capital", "u@orrin.example"]);
    expect(plan(r, b).people[0].action).toBe("leave");
    const c: Table = [CLIENT, ["Una Falk", "Analyst", "Orrin Capital", "", "Speaker"]];
    expect(plan(r, b, c).people[0]).toMatchObject({ action: "reprint", next: { type: "Speaker" } });
  });

  it("repairs broken accents and capitals", () => {
    const r = reg(["A1", "JosÃ©", "MuÃ±oz", "Partner", "Orrin", "j@orrin.example"], ["A2", "LINDA", "MCALLISTER", "Partner", "Orrin", "l@orrin.example"]);
    const b = printed(["A1", "JosÃ© MuÃ±oz", "Partner", "Orrin", "j@orrin.example"], ["A2", "LINDA MCALLISTER", "Partner", "Orrin", "l@orrin.example"]);
    const p = plan(r, b);
    expect(p.people.map((x) => [x.action, x.next?.name])).toEqual([["reprint", "José Muñoz"], ["reprint", "Linda McAllister"]]);
  });

  it("pulls the second badge when one person has two on the table", () => {
    const p = plan(reg(kim, ["A2", "Daniel", "Kim", "Partner", "Northlake", "dk@mail.example"]), printed(["A1", "Daniel Kim", "Partner", "Northlake", ""], ["A2", "Daniel Kim", "Partner", "Northlake", ""]));
    expect(p.people).toHaveLength(1);
    expect(p.people[0]).toMatchObject({ action: "leave" });
    expect(p.people[0].pull.map((b) => b.no)).toEqual(["002"]);
    expect(p.accounts.printed).toMatchObject({ leave: 1, pull: 1 });
  });
});

describe("an export with a filter left on", () => {
  const people: R[] = Array.from({ length: 12 }, (_, i) => [`A${i}`, `First${i}`, `Person${"abcdefghijkl"[i].repeat(6)}`, "Analyst", "Orrin", `p${i}@orrin.example`]);
  const b = printed(...people.map((r): [string, string, string, string, string] => [r[0], `${r[1]} ${r[2]}`, r[3], r[4], r[5]]));

  it("stops instead of pulling everybody's badge", () => {
    const p = plan(reg(...people.slice(0, 5)), b);
    expect(p.incomplete).toMatchObject({ missing: 7, printed: 12 });
    expect(p.counts.pull).toBe(0);
  });

  it("asks about a single badge that lost its registration", () => {
    const p = plan(reg(...people.slice(0, 11)), b);
    expect(p.incomplete).toBeNull();
    expect(p.questions).toHaveLength(1);
    expect(p.counts.pull).toBe(0);
  });
});

describe("after the print run", () => {
  it("has nothing left to do, and then only what changed since", () => {
    const r = reg(kim, ["A2", "Una", "Falk", "Analyst", "Orrin", "u@orrin.example"], ["A3", "Leo", "Brandt", "Analyst", "Orrin", "l@orrin.example", "Cancelled"]);
    const b = printed(["A1", "Danny Kim", "Partner", "Northlake", ""], ["A3", "Leo Brandt", "Analyst", "Orrin", ""]);
    const first = plan(r, b);
    expect(first.counts).toMatchObject({ reprint: 1, new: 1, pull: 1 });
    const next = markPrinted(first);
    const again = plan(r, next);
    expect(again.counts).toMatchObject({ reprint: 0, new: 0, pull: 0, leave: 2 });
    const later = r.map((x) => (x[0] === "A2" ? [...x.slice(0, 8), "Cancelled", x[9], "2026-10-06 06:00"] : x));
    expect(plan(later, next).counts).toMatchObject({ reprint: 0, new: 0, pull: 1, leave: 1 });
  });
});

describe("a lookup on email, for comparison", () => {
  it("prints shared mailboxes twice and loses the first one", () => {
    const rows: R[] = [["A1", "Marcus", "Bell", "CEO", "Orrin", "desk@orrin.example"], ["A2", "Helen", "Stroud", "CFO", "Orrin", "desk@orrin.example"]];
    const r = reg(...rows);
    const b = printed(...rows.map((x): [string, string, string, string, string] => [x[0], `${x[1]} ${x[2]}`, x[3], x[4], x[5]]));
    const inputs = { registration: readFile("registration", r).rows, printed: readFile("printed", b).rows };
    const wrong = lookupByEmail(inputs.registration, inputs.printed, plan(r, b));
    // Helen's email finds Marcus's badge first: his is pulled, hers is printed a second time.
    expect(wrong.map((w) => [w.name, w.what])).toEqual([["Marcus Bell", "no badge"], ["Helen Stroud", "two badges"]]);
  });
});

it("puts every row in one place, for any mix of rows", () => {
  let seed = 7;
  const pick = <T,>(xs: T[]): T => xs[(seed = (seed * 48271) % 2147483647) % xs.length];
  for (let round = 0; round < 150; round++) {
    const row = (i: number): R => [
      pick(["", `C${i}`, `C${i}`, "C1"]), pick(["Dan", "Daniel", "Marie", "Una"]), pick(["Kim", "Chan", "Chen", "Falk"]), pick(["CEO", "CFO", ""]),
      pick(["Orrin", "Orrin LLC", "Calder", ""]), pick(["desk@orrin.example", `x${i}@mail.example`, ""]), pick(["Accepted", "Accepted", "Cancelled", "Waitlisted", "Maybe"]),
      pick(["2026-08-01 09:00", "2026-09-01 09:00", ""]), pick(["2026-10-01 09:00", "2026-08-02 09:00", ""]),
    ];
    const r = reg(...Array.from({ length: 1 + (round % 9) }, (_, i) => row(i)));
    const b = printed(...Array.from({ length: round % 6 }, (_, i): [string, string, string, string, string] => { const x = row(i); return [x[0], `${x[1]} ${x[2]}`, x[3], x[4], x[5]]; }));
    const c: Table = [CLIENT, ...Array.from({ length: round % 3 }, (_, i) => { const x = row(i); return [`${x[1]} ${x[2]}`, x[3], x[4], x[5], "Speaker"]; })];
    let answers: Answers = {};
    let p = plan(r, b, c);
    for (let step = 0; step < 40; step++) {
      const sum = (o: object) => Object.values(o).reduce((a, n) => a + n, 0);
      expect(sum(p.accounts.registration)).toBe(r.length - 1);
      if (!p.incomplete) {
        expect(sum(p.accounts.printed)).toBe(b.length - 1);
        expect(p.counts.leave + p.counts.reprint + p.counts.new).toBe(p.headcount);
      }
      if (!p.questions.length) break;
      const q = p.questions[0];
      answers = { ...answers, [q.id]: pick(q.options).value };
      p = plan(r, b, c, answers);
    }
    expect(p.questions).toEqual([]);
    if (!p.incomplete) {
      expect(markPrinted(p).length - 1).toBe(p.headcount);
      const again = plan(r, markPrinted(p), c, answers);
      if (!again.questions.length && !again.incomplete) expect(again.counts, JSON.stringify([r, b, c, answers, markPrinted(p), again.people], null, 1)).toMatchObject({ new: 0, reprint: 0, pull: 0 });
    }
  }
});
