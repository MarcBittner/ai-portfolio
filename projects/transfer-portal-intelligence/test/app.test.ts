import { createHash, randomUUID } from "crypto";
import { describeFilters, impossiblePosition, validateFilters } from "../lib/filters";
import { validateRow } from "../lib/pipeline";
import { parseQuery, ruleParse } from "../lib/nl";
import { checkModel } from "../lib/suggest";
import { checkPicks, partialAnswer } from "../lib/ask";
import { statText } from "../lib/domain";
import type { AthleteCard } from "../lib/queries";
import { WORLD_VERSION, generate } from "../lib/gen";
import { bySourceRule, pageOf } from "../lib/queries";
import { surplus } from "../lib/state";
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

describe("the sample question about weight", () => {
  it("sets a weight filter, the position and the status without a model", () => {
    const r = ruleParse("best available left tackle over 300 pounds");
    expect(r.filters).toEqual({ sport: "Football", position: ["OL"], status: ["portal"], weight_min: 300 });
    expect(r.unknown).toEqual([]);
    expect(describeFilters(r.filters)).toContain("300 lb or more");
  });
  it("does not read a maximum weight as a minimum, or a defensive tackle as an offensive one", () => {
    expect(ruleParse("cornerbacks under 190 pounds").filters.weight_min).toBeUndefined();
    expect(ruleParse("defensive tackles 280+ lbs").filters).toMatchObject({ position: ["DL"], weight_min: 280 });
  });
  it("refuses a weight nobody can have", () => {
    expect(validateFilters({ weight_min: "9000" }).rejected.length).toBe(1);
  });
});

describe("search page limits", () => {
  it("keeps the page inside the results whatever the address says", () => {
    expect(pageOf("9999", 60)).toBe(3);
    expect(pageOf("99999999999999", 60)).toBe(3);
    expect(pageOf("2", 60)).toBe(2);
    for (const bad of ["", "0", "-4", "1.5", "x"]) expect(pageOf(bad, 60)).toBe(1);
    expect(pageOf("7", 0)).toBe(1);
  });
  it("names a position the sport does not have", () => {
    expect(impossiblePosition({ sport: "Basketball", position: ["QB"] })).toBe("Basketball has no QB position. Change the sport or the position.");
    expect(impossiblePosition({ sport: "Basketball", position: ["C"] })).toBeNull();
    expect(impossiblePosition({ position: ["QB"] })).toBeNull();
    expect(impossiblePosition({ sport: "Football", position: ["QB", "PG"] })).toBeNull();
  });
});

describe("stat text", () => {
  it("prints a per-game figure in basketball and a plain count elsewhere", () => {
    expect(statText(102, "points a game")).toBe("10.2 points a game");
    expect(statText(3800, "pass yds")).toBe("3800 pass yds");
  });
  it("leaves no scaled label in the data", () => {
    expect(generate().athletes.filter((a) => /x10/.test(a.stat_label))).toEqual([]);
  });
});

describe("source rule", () => {
  const s = (feed: string, day: number, value: string) => ({ feed, day, value });
  it("takes the most trusted feed first, then the newest", () => {
    expect(bySourceRule([s("JUCO feed", 9, "PG"), s("Roster feed", 3, "SG"), s("Portal feed", 12, "SF")]).map((x) => x.value)).toEqual(["SG", "SF", "PG"]);
    expect(bySourceRule([s("Roster feed", 0, "6'2"), s("Roster feed", 7, "6'3")])[0].value).toBe("6'3");
    expect(bySourceRule([])).toEqual([]);
  });
});

describe("too many visitors", () => {
  it("drops those who never came back before a reader who did, however many arrive after them", () => {
    const reader = { id: "reader", created_at: 1000, seen_at: 61000 };
    const once = Array.from({ length: 300 }, (_, i) => ({ id: `once${i}`, created_at: 70000 + i, seen_at: 70000 + i }));
    const gone = surplus([reader, ...once], 200);
    expect(gone.length).toBe(101);
    expect(gone).not.toContain("reader");
    expect(gone).toContain("once0");
    expect(gone).not.toContain("once299");
  });
  it("never removes somebody who has just arrived, however full it is", () => {
    const now = 100 * 3600000, back = Array.from({ length: 5000 }, (_, i) => ({ id: `back${i}`, created_at: 0, seen_at: now - i }));
    expect(surplus([...back, { id: "new", created_at: now - 1000, seen_at: now - 1000 }], 2000, now)).not.toContain("new");
  });
  it("drops the longest idle reader when all of them came back", () => {
    expect(surplus([1, 2, 3].map((n) => ({ id: `r${n}`, created_at: 0, seen_at: n })), 2)).toEqual(["r1"]);
  });
});

describe("streamed answer", () => {
  it("shows the summary while the reply is still arriving", () => {
    expect(partialAnswer('{"ans')).toBe("");
    expect(partialAnswer('{"answer":"Al Bo is 6\\')).toBe("Al Bo is 6");
    expect(partialAnswer('{"answer":"Al \\"Bo\\" leads.","picks":[{"id"')).toBe('Al "Bo" leads.');
    expect(partialAnswer('{"answer":"caf\\u00')).toBe("caf");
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

  it("does not accept a class or a height that differs as agreement", () => {
    const near = { ...cand, reasons: ["last name", "first name", "position", "class (one year on)", "height (1 in off)"] };
    const s = checkModel({ candidate_id: "a1", verdict: "merge", fields: ["last", "class", "height"], reason: "Same class and height." }, { ...rec, previous_school: "Carver Tech" }, [near], "test")!;
    expect(s.fields).toEqual(["last"]);
    expect(s.reason).toBe("Last name, first name and position agree; home town is not listed.");
  });

  it("keeps the reason when the model also cites the sport, which every candidate shares", () => {
    const s = checkModel({ candidate_id: "a1", verdict: "merge", fields: ["sport", "last", "class"], reason: "Same class and last name." }, rec, [cand], "test")!;
    expect(s).toMatchObject({ verdict: "merge", fields: ["sport", "last", "class"], reason: "Same class and last name." });
    expect(s.tierNote).not.toMatch(/removed|did not match/);
  });

  it("keeps an unsure reply that names no candidate, and still refuses a merge that names none", () => {
    const s = checkModel({ candidate_id: null, verdict: "unsure", fields: ["last"], reason: "Too little is listed." }, rec, [cand], "test")!;
    expect(s).toMatchObject({ verdict: "unsure", candidate_id: "a1", fields: ["last"], reason: "Too little is listed." });
    expect(checkModel({ candidate_id: null, verdict: "merge", fields: ["last"], reason: "x" }, rec, [cand], "test")).toBeNull();
  });

  it("does not accept a compatible position as the same position", () => {
    const near = { ...cand, reasons: ["last name", "first name", "position (compatible)", "class"] };
    expect(checkModel({ candidate_id: "a1", verdict: "unsure", fields: ["last", "position"], reason: "Same position." }, rec, [near], "test")!.fields).toEqual(["last"]);
  });

  it("shows a long reason whole and puts names where the model wrote ids", () => {
    const reason = "Two brothers from the same town and school. a1 matches the class and the height exactly, and the other one differs on both, so the first initial alone cannot settle it but the class and the height can.";
    const s = checkModel({ candidate_id: "a1", verdict: "merge", fields: ["last"], reason }, { ...rec, previous_school: "Carver Tech" }, [cand], "test")!;
    expect(s.reason).toBe(reason.replace("a1", "Landon Marhart"));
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
  const row = { id: "a1", first: "Al", last: "Bo", sport: "Basketball", position: "PF", cls: "JR", elig_left: 2, height: 81, weight: 230, home_town: "Tyler, TX", status: "portal", stat_label: "points a game", stat_value: 184, prod: "High" } as AthleteCard;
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

  it("has a version that changes with the data, so a database with older data is filled again", () => {
    expect(WORLD_VERSION).toBe(createHash("sha256").update(JSON.stringify(w)).digest("hex").slice(0, 12));
  });

  it("has no name with a tripled letter", () => {
    const names = [...w.athletes.map((a) => a.last), ...w.records.map((r) => String(r.fields.last ?? "")), ...w.provider.map((p) => p.last)];
    expect(names.filter((n) => /(.)\1\1/i.test(n))).toEqual([]);
  });

  it("is the same world every time", () => {
    expect(w.athletes.length).toBeGreaterThan(1500);
    expect(JSON.stringify(generate().athletes.slice(0, 50))).toBe(JSON.stringify(w.athletes.slice(0, 50)));
  });
});
