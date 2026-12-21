import { randomUUID } from "crypto";
import { q } from "../lib/db";
import { validateFilters } from "../lib/filters";
import { validateRow } from "../lib/pipeline";
import { parseQuery, ruleParse } from "../lib/nl";
import { accuracy, decide, reviewQueue } from "../lib/review";
import { checkModel } from "../lib/suggest";
import { feedEvents, searchAthletes } from "../lib/queries";
import { advanceDay, ensureVisitor, resetVisitor, SESSION_CAP } from "../lib/state";

describe("filter validation", () => {
  it("refuses unknown fields", () => {
    const v = validateFilters({ sport: "Football", salary: "100", "x; DROP TABLE athletes": "1" });
    expect(v.filters).toEqual({ sport: "Football" });
    expect(v.rejected.length).toBe(2);
  });

  it("refuses SQL injection text and keeps the tables", async () => {
    const v = validateFilters({ sport: "Football'; DROP TABLE athletes;--", q: "x' OR 1=1 --", position: "WR' OR '1'='1", state: "TX;DELETE", height_min: "70 OR 1=1" });
    expect(v.filters).toEqual({});
    expect(v.rejected.length).toBe(5);
    const vid = randomUUID();
    await ensureVisitor(vid);
    const { total } = await searchAthletes(vid, 1, v.filters);
    expect(total).toBeGreaterThan(1500);
    expect((await q<{ n: number }>("SELECT count(*)::int AS n FROM athletes"))[0].n).toBeGreaterThan(1500);
  });

  it("maps status synonyms from a model reply to allowed values", () => {
    expect(validateFilters({ status: "uncommitted" }).filters).toEqual({ status: ["portal"] });
    expect(validateFilters({ status: ["available", "committed"] }).filters).toEqual({ status: ["portal", "committed"] });
  });

  it("answers from the rule parser alone when no model gateway is configured", async () => {
    delete process.env.LLM_GATEWAY_URL;
    const r = await parseQuery("elite pitchers taller than 6'3\"", randomUUID());
    expect(r.tier).toBe("rules");
    expect(r.tierNote).toMatch(/gateway busy or down/);
    expect(r.filters).toMatchObject({ sport: "Baseball", position: ["RHP", "LHP"], prod: ["Elite"], height_min: 75 });
  });

  it("answers a plain-English request with visible filters and lists what it could not map", () => {
    const r = ruleParse("junior corners from Texas still uncommitted with a flurble");
    expect(r.filters).toMatchObject({ sport: "Football", position: ["CB"], cls: ["JR"], state: ["TX"], status: ["portal"] });
    expect(r.unknown).toContain("flurble");
    expect(r.tier).toBe("rules");
  });
});

describe("example searches", () => {
  it("each suggested request returns athletes on day 1", async () => {
    const vid = randomUUID();
    await ensureVisitor(vid);
    for (const text of ["junior corners from Texas still uncommitted", "basketball guards with an agent", "quarterbacks with 2 years left in the Tri-River Conference", "elite pitchers taller than 6'3\""]) {
      const r = ruleParse(text);
      expect(r.rejected).toEqual([]);
      const { total } = await searchAthletes(vid, 1, r.filters);
      expect(total).toBeGreaterThan(0);
    }
  });
});

describe("pipeline", () => {
  it("rejects bad rows with a reason", () => {
    const ctx = () => ({ feed: "portal" as const, day: 3, seen: new Set<string>() });
    const base = { row_id: "x1", first: "Al", last: "Bo", sport: "Football", position: "WR", class: "JR", height: 72, weight: 200 };
    expect(validateRow(base, ctx())).toBeNull();
    expect(validateRow({ ...base, last: "" }, ctx())).toBe("missing last name");
    expect(validateRow({ ...base, sport: "Lacrosse" }, ctx())).toBe("unknown sport");
    expect(validateRow({ ...base, height: 9 }, ctx())).toBe("height outside 60-90 in");
    expect(validateRow({ ...base, class: "XX" }, ctx())).toBe("unknown class");
    expect(validateRow({ ...base, listed_day: 9 }, ctx())).toBe("listed date is in the future");
    const c = ctx();
    expect(validateRow(base, c)).toBeNull();
    expect(validateRow(base, c)).toBe("duplicate row id in this run");
  });

  it("counts rejected rows per feed and never lets one through", async () => {
    const rows = await q<{ feed: string; bad: number; good: number }>("SELECT feed, count(*) FILTER (WHERE NOT accepted)::int AS bad, count(*) FILTER (WHERE accepted)::int AS good FROM source_records GROUP BY feed");
    expect(rows.length).toBe(4);
    for (const r of rows) {
      expect(r.bad).toBeGreaterThan(0);
      expect(r.good).toBeGreaterThan(r.bad);
    }
    const leaked = await q("SELECT 1 FROM source_records WHERE NOT accepted AND reject_reason IS NULL");
    expect(leaked.length).toBe(0);
    const linkedRejected = await q("SELECT 1 FROM links l JOIN source_records r ON r.id = l.record_id WHERE NOT r.accepted");
    expect(linkedRejected.length).toBe(0);
  });
});

describe("visitors", () => {
  it("isolates two visitors", async () => {
    const a = randomUUID(), b = randomUUID();
    await ensureVisitor(a);
    await ensureVisitor(b);
    await advanceDay(a);
    await advanceDay(a);
    expect((await ensureVisitor(a)).day).toBe(3);
    expect((await ensureVisitor(b)).day).toBe(1);
    await q("INSERT INTO lists (visitor, name, filters, seen_ids, seen_day) VALUES ($1, 'mine', '{}', '[]', 1)", [a]);
    expect((await q("SELECT 1 FROM lists WHERE visitor = $1", [b])).length).toBe(0);
    await resetVisitor(a);
    expect((await ensureVisitor(a)).day).toBe(1);
    expect((await q("SELECT 1 FROM lists WHERE visitor = $1", [a])).length).toBe(0);
  });

  it("caps stored sessions", async () => {
    for (let i = 0; i < SESSION_CAP + 20; i++) await ensureVisitor(randomUUID());
    const n = (await q<{ n: number }>("SELECT count(*)::int AS n FROM visitors"))[0].n;
    expect(n).toBeLessThanOrEqual(SESSION_CAP);
  });
});

describe("advance one day", () => {
  it("changes the feed, the search and the review queue", async () => {
    const vid = randomUUID();
    await ensureVisitor(vid);
    const before = await feedEvents(vid, 1, true, [], [], 500);
    const portal1 = await searchAthletes(vid, 1, { status: ["portal"] });
    let day = 1;
    for (let i = 0; i < 12; i++) day = await advanceDay(vid);
    const after = await feedEvents(vid, day, true, [], [], 500);
    expect(after.length).toBeGreaterThan(before.length);
    expect(after.some((e) => e.day > 1)).toBe(true);
    const portal13 = await searchAthletes(vid, day, { status: ["portal"] });
    expect(portal13.total).not.toBe(portal1.total);
    expect((await reviewQueue(vid, day)).length).toBeGreaterThan((await reviewQueue(vid, 1)).length);
  });

  it("approvals move the accuracy figures and stay with the visitor", async () => {
    const vid = randomUUID(), other = randomUUID();
    await ensureVisitor(vid);
    await ensureVisitor(other);
    const day = 40;
    const queue = await reviewQueue(vid, day);
    const key = await q<{ record_id: string; athlete_id: string }>("SELECT record_id, athlete_id FROM truth_key WHERE athlete_id IS NOT NULL");
    const truth = new Map(key.map((k) => [k.record_id, k.athlete_id]));
    const item = queue.find((i) => i.candidates.some((c) => c.athlete_id === truth.get(i.record_id)))!;
    expect(item).toBeDefined();
    const before = await accuracy(vid, day);
    expect(await decide(vid, day, item.record_id, truth.get(item.record_id)!)).toBeNull();
    const after = await accuracy(vid, day);
    expect(after.appr_links).toBe(before.appr_links + 1);
    expect(after.appr_correct).toBe(before.appr_correct + 1);
    expect((await accuracy(other, day)).appr_links).toBe(0);
    expect(await decide(vid, day, item.record_id, "a0001-not-a-candidate")).not.toBeNull();
  });
});

import { createList, listViews, markSeen, saveNote } from "../lib/lists";
import { teamFits, teamNeeds } from "../lib/teams";
import { insights } from "../lib/insights";
import { coverage, feedSummary, providerCompare, rejectReasons } from "../lib/pipelineq";
import { POSITIONS } from "../lib/domain";

describe("smart lists", () => {
  it("shows who joined and who left after the day advances, and clears on mark seen", async () => {
    const vid = randomUUID();
    await ensureVisitor(vid);
    expect(await createList(vid, 1, "portal football", { sport: "Football", status: "portal" })).toBeNull();
    expect(await createList(vid, 1, "bad", { sport: "Football", salary: "9" })).toMatch(/not accepted/);
    expect(await createList(vid, 1, "empty", {})).toMatch(/at least one filter/);
    const before = (await listViews(vid, 1))[0];
    expect(before.joined.length).toBe(0);
    expect(before.left.length).toBe(0);
    const later = (await listViews(vid, 20))[0];
    expect(later.joined.length).toBeGreaterThan(0);
    expect(later.left.length).toBeGreaterThan(0);
    expect(later.total).toBeGreaterThan(0);
    await markSeen(vid, 20, later.id);
    const cleared = (await listViews(vid, 20))[0];
    expect(cleared.joined.length + cleared.left.length).toBe(0);
  });

  it("keeps notes per visitor and rejects unknown statuses", async () => {
    const a = randomUUID(), b = randomUUID();
    await ensureVisitor(a);
    await ensureVisitor(b);
    expect(await saveNote(a, "a0005", "offered", "film on Tuesday")).toBeNull();
    expect(await saveNote(a, "a0005", "signed", "")).toBe("unknown status");
    expect(await saveNote(a, "zzzz", "", "x")).toBe("unknown athlete");
    expect((await q("SELECT 1 FROM notes WHERE visitor = $1", [b])).length).toBe(0);
  });
});

describe("team needs", () => {
  it("computes open slots from the roster and offers only fitting portal athletes", async () => {
    const vid = randomUUID();
    await ensureVisitor(vid);
    const needs = await teamNeeds(vid, 30, "s3");
    expect(needs.length).toBe(Object.values(POSITIONS).flat().length);
    for (const n of needs) expect(n.open).toBe(Math.max(0, n.target - n.returning));
    expect(needs.some((n) => n.open > 0)).toBe(true);
    const fits = await teamFits(vid, 30, "s3", "Football", needs);
    expect(fits.length).toBeGreaterThan(0);
    for (const f of fits) {
      expect(f.athlete.status).toBe("portal");
      expect(f.athlete.sport).toBe("Football");
      expect(f.need.position).toBe(f.athlete.position);
      expect(f.need.open).toBeGreaterThan(0);
      expect(f.athlete.elig_left).toBeGreaterThanOrEqual(1);
      expect(f.reason).toContain("open");
    }
  });
});

describe("insights and pipeline", () => {
  it("move with the day and agree with each other", async () => {
    const vid = randomUUID();
    await ensureVisitor(vid);
    const a = await insights(vid, 1);
    const b = await insights(vid, 30);
    expect(b.totals.entered).toBeGreaterThan(a.totals.entered);
    expect(b.totals.committed).toBeGreaterThan(a.totals.committed);
    expect(b.conf.reduce((n, c) => n + c.arrived, 0)).toBe(b.totals.committed);
    expect(b.teams.reduce((n, t) => n + t.arrivals, 0)).toBe(b.totals.committed);
    expect(b.ttc.n).toBe(b.totals.committed);
  });

  it("counts rejects, lag and coverage from the stored rows, and compares a provider", async () => {
    const vid = randomUUID();
    await ensureVisitor(vid);
    const sum = await feedSummary(15);
    expect(sum.map((s) => s.feed)).toEqual(["portal", "juco", "hs", "roster"]);
    for (const s of sum) expect(s.rejected).toBeGreaterThan(0);
    const reasons = await rejectReasons(15);
    expect(reasons.reduce((n, r) => n + r.n, 0)).toBe(sum.reduce((n, s) => n + s.rejected, 0));
    const cov = await coverage(15);
    expect(cov.find((c) => c.feed === "roster")!.pct.first).toBe(100);
    const p = await providerCompare(vid, 15);
    expect(p.matched + p.adds).toBe(p.total);
    expect(p.adds).toBeGreaterThan(0);
    expect(p.dis_height + p.dis_position + p.dis_agent).toBeGreaterThan(0);
  });
});

describe("model suggestions are checked against the data", () => {
  const cand = { id: "a1", first: "Landon", last: "Marhart", position: "LB", cls: "FR", height: 72, home_town: "Rockford, IL", origin: "Carver Tech", score: 0.7, reasons: ["last name", "first name", "position", "class", "height"] };
  const rec = { first: "Landon", last: "Marhart", previous_school: null, home_town: null };

  it("removes cited fields that do not agree and refuses a confident merge on invented evidence", () => {
    const s = checkModel({ candidate_id: "a1", verdict: "merge", fields: ["first", "last", "home_town", "previous_school"], reason: "All details match including hometown." }, rec, [cand], "test")!;
    expect(s.fields).not.toContain("home_town");
    expect(s.fields).not.toContain("previous_school");
    expect(s.verdict).toBe("unsure");
    expect(s.reason).not.toMatch(/hometown/i);
  });

  it("accepts a well-supported reply unchanged and drops unknown candidates", () => {
    const ok = checkModel({ candidate_id: "a1", verdict: "merge", fields: ["last", "height"], reason: "Same name and height." }, { ...rec, previous_school: "Carver Tech" }, [cand], "test")!;
    expect(ok.verdict).toBe("merge");
    expect(ok.reason).toBe("Same name and height.");
    expect(checkModel({ candidate_id: "zzz", verdict: "merge", fields: ["last"], reason: "x" }, rec, [cand], "test")).toBeNull();
    expect(checkModel({ verdict: "maybe", reason: "x" }, rec, [cand], "test")).toBeNull();
  });
});
