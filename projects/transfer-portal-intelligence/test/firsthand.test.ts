import { execSync } from "child_process";
import { join } from "path";
import { reason } from "../lib/askreal";
import { LAW, REPORTED_BEFORE_WINDOW, clockFact, quietSeasons, transferFact } from "../lib/law";
import { MIN_GROUP, counted, cut, group } from "../lib/payranges";
import { TIERS, priv } from "../lib/priv";
import type { AthleteCard } from "../lib/queries";
import { parseReal } from "../lib/rnl";
import { coachReason, sure } from "../lib/real";
import { idFromSlug, playerHref } from "../lib/ui";
import { withDefaults } from "../lib/store";
import { database } from "./world";

const ROOT = join(__dirname, "..");

describe("a number stays with its season and its school", () => {
  const row = { id: "fb:1", name: "A B", sport: "football", status: "portal", team_name: "Miami", weight: 200, height: null, facts: {}, gp: 14 } as never;
  it("names the school of that season when he has moved since", () => {
    expect(reason(row, undefined, 14, "Duke")).toBe("Started 14 games in 2025 at Duke, listed at 200 pounds.");
    expect(reason(row, undefined, 14)).toBe("Started 14 games in 2025, listed at 200 pounds.");
  });
  it("gives no number of games where the source only counts box scores", () => {
    expect(sure({ gp: 1, gs: null }, true).gp).toBeNull();
    expect(sure({ gp: 13, gs: 13 }, true).gp).toBe(13);
    expect(sure({ gp: 9, gs: null }, false).gp).toBe(9);
  });
  it("dates a head coach by the month he was hired", () => {
    expect(coachReason({ coach: "X", coach_note: "X is listed as head coach, hired November 25, 2025." })).toBe("New head coach since November 2025.");
    expect(coachReason({ coach: "Y", coach_note: "Y is listed as head coach, hired December 11, 2026; Z is listed for 13 games this season." })).toBe("The head coach changed in December 2026.");
    expect(coachReason({ coach: "Y", coach_note: "Y is listed as head coach." })).toBeNull();
  });
});
describe("a question about real players", () => {
  it("reads the rehearsed sentence and says that left tackle is not in the data", () => {
    const r = parseReal("best available left tackle over 300 pounds", "football");
    expect(r.f).toMatchObject({ pos: ["OL"], status: ["portal"], weight_min: 300 });
    expect(r.notes.join(" ")).toMatch(/offensive line, not left tackle/i);
  });
});

describe("the new law", () => {
  it("starts everyone at zero, whatever he did before", () => {
    expect(transferFact(2, "unsigned").value).toBe("No limit today");
    expect(transferFact(2, "signed").value).toBe("Not used");
    expect(transferFact(2, "signed").note).toMatch(/NCAA's reading/);
  });
  it("gives a graduate the exception that section 112 (3) (D) names, and says unknown where the data is silent", () => {
    expect(transferFact(1, "signed", "GR")).toMatchObject({ value: "Not used", note: expect.stringContaining("graduate degree costs him no year") });
    expect(LAW.rules[0].signed).toMatch(/sport is dropped.*head coach leaves.*graduate degree/);
    expect(LAW.rules[1].signed).toMatch(/19th birthday.*first enrolls full time/);
    expect(clockFact(null, "JR", "signed").value).toBe("Unknown");
  });
  it("does not write a senior off who hardly played in two seasons", () => {
    const quiet = quietSeasons("football", [{ season: 2026, label: "2026", gp: null, gs: null }, { season: 2025, label: "2025", gp: 13, gs: 13 }, { season: 2024, label: "2024", gp: 4, gs: 2 }, { season: 2023, label: "2023", gp: 1, gs: 0 }]);
    expect(quiet).toEqual(["2023", "2024"]);
    expect(clockFact(1, "SR", "unsigned", "football", quiet).note).toMatch(/four games or fewer in 2023 and 2024.*may have one left/);
  });
  it("calls a football date before January 4 a report, not an entry", () => {
    expect(REPORTED_BEFORE_WINDOW("football", "2026-12-27")).toBe(true);
    expect(REPORTED_BEFORE_WINDOW("football", "2027-01-04")).toBe(false);
    expect(REPORTED_BEFORE_WINDOW("football", "2026-01-16")).toBe(false);
  });
});

describe("private facts", () => {
  it("refuses to make any for a real player", () => {
    for (const id of ["fb:5076098", "mb:5105565"]) expect(() => priv({ id } as AthleteCard)).toThrow(/real player/);
  });
  it("keeps the page of a real player free of the code that makes them", () => {
    expect(execSync("cat components/player/Real.tsx", { cwd: ROOT, encoding: "utf8" })).not.toMatch(/lib\/priv|lib\/me|lib\/agency/);
  });
  it("carries a real id through an address and back", () => {
    expect(playerHref("fb:123")).toBe("/players/fb-123");
    expect(idFromSlug("fb-123")).toBe("fb:123");
    expect(idFromSlug("a0121")).toBe("a0121");
  });
});

it("never lets one visitor's board reach the next visitor", () => {
  withDefaults("board").items.push({ id: "fb:1", name: "A", pos: "OL", column: "watching", why: "", by: "You", at: "2026-12-28" });
  withDefaults("me")["a0121"] = {} as never;
  expect(withDefaults("board").items).toEqual([]);
  expect(withDefaults("me")).toEqual({});
});

describe("pay ranges", () => {
  it.each(["football", "basketball"] as const)("show no range for a small group in %s, with or without a cut", (sport) => {
    const seen = { yes: 0, no: 0 };
    for (const pos of new Set(counted(sport, "1.2").map((c) => c.pos))) for (let t = 0; t < TIERS.length; t++) {
      const g = group(sport, "1.2", pos, t);
      expect(!!g.range).toBe(g.n >= MIN_GROUP);
      seen[g.range ? "yes" : "no"]++;
      for (const by of ["level", "year"] as const) for (const r of cut(sport, "1.2", pos, t, by)) {
        if (r.range) expect(r.n).toBeGreaterThanOrEqual(MIN_GROUP);
        if (r.range && g.n !== r.n) expect(g.n - r.n).toBeGreaterThanOrEqual(MIN_GROUP);
      }
    }
    expect(seen.yes).toBeGreaterThan(5);
    expect(seen.no).toBeGreaterThan(0);
  });
});

it("finds real players in the database in the promised order", async () => {
  const { db } = await database();
  await db.exec(`reset role; insert into r_teams (id, sport, name) values ('fb:1', 'football', 'Test State');
    insert into r_players (id, sport, name, team_id, pos, status, weight, sort_weight) values
    ('fb:1', 'football', 'Light Man', 'fb:1', 'OL', 'portal', 290, 99), ('fb:2', 'football', 'Heavy Bench', 'fb:1', 'OL', 'portal', 320, 1),
    ('fb:3', 'football', 'Heavy Starter', 'fb:1', 'OL', 'portal', 310, 50), ('fb:4', 'football', 'Heavy Home', 'fb:1', 'OL', 'rostered', 330, 80)`);
  const r = await db.query<{ name: string; total: string }>(`select name, total from r_search('{"sport":"football","pos":["OL"],"status":["portal"],"weight_min":300}'::jsonb)`);
  expect(r.rows.map((x) => x.name)).toEqual(["Heavy Starter", "Heavy Bench"]);
  expect(Number(r.rows[0].total)).toBe(2);
  await db.close();
}, 60000);
