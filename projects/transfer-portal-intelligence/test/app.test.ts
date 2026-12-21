import { randomUUID } from "crypto";
import { validateFilters } from "../lib/filters";
import { validateRow } from "../lib/pipeline";
import { parseQuery, ruleParse } from "../lib/nl";
import { checkModel } from "../lib/suggest";
import { checkPicks } from "../lib/ask";
import type { AthleteCard } from "../lib/queries";
import { generate } from "../lib/gen";
import { readFileSync } from "fs";
import { join } from "path";

describe("filter validation", () => {
  it("refuses unknown fields", () => {
    const v = validateFilters({ sport: "Football", salary: "100", "x; DROP TABLE athletes": "1" });
    expect(v.filters).toEqual({ sport: "Football" });
    expect(v.rejected.length).toBe(2);
  });

  it("refuses SQL injection text", () => {
    const v = validateFilters({ sport: "Football'; DROP TABLE athletes;--", q: "x' OR 1=1 --", position: "WR' OR '1'='1", state: "TX;DELETE", height_min: "70 OR 1=1" });
    expect(v.filters).toEqual({});
    expect(v.rejected.length).toBe(5);
  });

  it("maps status synonyms from a model reply to allowed values", () => {
    expect(validateFilters({ status: "uncommitted" }).filters).toEqual({ status: ["portal"] });
    expect(validateFilters({ status: ["available", "committed"] }).filters).toEqual({ status: ["portal", "committed"] });
  });

  it("answers from the rule parser alone when no model gateway is configured", async () => {
    delete process.env.LLM_GATEWAY_URL;
    delete process.env.ANTHROPIC_API_KEY;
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

describe("answer picks are checked against the rows", () => {
  const row = { id: "a1", first: "Al", last: "Bo", sport: "Basketball", position: "PF", cls: "JR", elig_left: 2, height: 81, weight: 230, home_town: "Tyler, TX", status: "portal", stat_label: "pts/game x10", stat_value: 184, prod: "High" } as AthleteCard;
  it("drops athletes that were not in the rows and replaces a sentence with a number that is not in the row", () => {
    const p = checkPicks([{ id: "zz", why: "Great." }, { id: "a1", why: "Averages 22.5 points." }], [row]);
    expect(p.length).toBe(1);
    expect(p[0].why).not.toMatch(/22\.5/);
  });
  it("keeps a sentence whose numbers are in the row", () => {
    expect(checkPicks([{ id: "a1", why: "18.4 points a game at 6'9\" with 2 years left." }], [row])[0].why).toMatch(/18\.4/);
  });
});

describe("seed rows", () => {
  const sql = readFileSync(join(__dirname, "../supabase/migrations/0001_schema.sql"), "utf8");
  const cols = (table: string) => {
    const m = sql.match(new RegExp(`create table ${table} \\(([\\s\\S]*?)\\n?\\);`));
    return m![1].split(/,\s*(?![^()]*\))/).map((c) => c.trim().split(/\s+/)[0]).filter((c) => c && !["primary", "foreign"].includes(c));
  };
  const w = generate();

  it("carry exactly the columns of the tables they are inserted into", () => {
    expect(Object.keys(w.athletes[0]).sort()).toEqual(cols("athletes").sort());
    expect(Object.keys(w.events[0]).sort()).toEqual(cols("events").filter((c) => c !== "id").sort());
    expect(Object.keys(w.records[0]).sort()).toEqual(cols("source_records").sort());
    expect(Object.keys(w.links[0]).sort()).toEqual(cols("links").sort());
    expect(Object.keys(w.truth[0]).sort()).toEqual(cols("truth_key").sort());
    expect(Object.keys(w.stats[0]).sort()).toEqual(cols("stats").sort());
    expect(Object.keys(w.provider[0]).sort()).toEqual(cols("provider_records").sort());
  });

  it("is the same world every time", () => {
    expect(w.athletes.length).toBeGreaterThan(1500);
    expect(JSON.stringify(generate().athletes.slice(0, 50))).toBe(JSON.stringify(w.athletes.slice(0, 50)));
  });
});
