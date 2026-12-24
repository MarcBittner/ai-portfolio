import { type PGlite } from "@electric-sql/pglite";
import { DAYS } from "../lib/domain";
import { type World } from "../lib/gen";
import { enteredTotal } from "../lib/insights";
import { fieldRows, inches, type AthleteCard, type SourceRecord } from "../lib/queries";
import { type Accuracy, type ReviewItem } from "../lib/review";
import { VISITOR, database } from "./world";

let db: PGlite, world: World;
let rpc: <T>(fn: string, ...args: unknown[]) => Promise<T>;
beforeAll(async () => { ({ db, world, rpc } = await database()); });
afterAll(() => db.close());
afterEach(() => db.query("delete from decisions"));

const queue = (day: number) => rpc<ReviewItem[]>("tpi_review_queue", day);
const accuracy = (day: number) => rpc<Accuracy>("tpi_accuracy", day);
const approve = (record: string, athlete: string | null) =>
  db.query("insert into decisions (visitor, record_id, verdict, athlete_id) values ($1, $2, $3, $4)", [VISITOR, record, athlete ? "merge" : "no_match", athlete]);

describe("destinations review can go wrong", () => {
  it("a careless approval of every first candidate lowers precision and is counted as a trap", async () => {
    for (const it of await queue(DAYS)) await approve(it.record_id, it.candidates[0].athlete_id);
    const a = await accuracy(DAYS);
    expect(a.rule_correct).toBe(a.rule_links);
    expect(a.appr_correct).toBeLessThan(a.appr_links);
    expect(a.trap_wrong).toBe(a.appr_links - a.appr_correct);
  });

  it("approving the right athlete and refusing the newcomers gives full precision and recall", async () => {
    const truth = new Map(world.truth.map((t) => [t.record_id, t.athlete_id]));
    for (const it of await queue(DAYS)) await approve(it.record_id, truth.get(it.record_id)!);
    const a = await accuracy(DAYS);
    expect(a.appr_correct).toBe(a.appr_links);
    expect(a.rule_links + a.appr_links).toBe(a.should_link);
    expect(a.trap_wrong).toBe(0);
  });

  it("has two of the ambiguous cases waiting on day 1", async () => {
    const trap = new Map(world.truth.map((t) => [t.record_id, t.trap]));
    expect((await queue(1)).filter((i) => ["brother_initial", "newcomer"].includes(trap.get(i.record_id) ?? "")).length).toBe(2);
  });
});

describe("the printed source rule", () => {
  const contradictions = async (day: number) => {
    const cards = await rpc<AthleteCard[]>("tpi_cards", day, world.athletes.map((a) => a.id));
    const bad: string[] = [];
    for (const c of cards.filter((x) => x.status !== "rostered" || x.id.endsWith("7"))) {
      const recs = await rpc<SourceRecord[]>("tpi_profile_recs", day, c.id);
      const shown = Object.fromEntries(fieldRows(c, recs, world.events.filter((e) => e.athlete_id === c.id && e.day <= day)).map((f) => [f.field, f.platform]));
      const card: Record<string, string> = { Position: c.position, Class: c.cls, Height: inches(c.height), Weight: `${c.weight} lb`, "Home town": c.home_town };
      for (const [k, v] of Object.entries(card)) if (shown[k] !== v) bad.push(`${c.id} ${k}: profile ${shown[k]}, search ${v}`);
    }
    expect(cards.length).toBeGreaterThan(1500);
    return bad;
  };
  it("gives search the same values as the profile, on day 1 and at the end", async () => {
    expect(await contradictions(1)).toEqual([]);
    expect(await contradictions(DAYS)).toEqual([]);
  });
  it("lists the value it uses first, and gives two rows of one feed different dates when they differ", async () => {
    const bad: string[] = [];
    for (const c of await rpc<AthleteCard[]>("tpi_cards", 1, world.athletes.map((a) => a.id))) {
      if (c.status === "rostered") continue;
      const recs = await rpc<SourceRecord[]>("tpi_profile_recs", 1, c.id);
      for (const f of fieldRows(c, recs, world.events.filter((e) => e.athlete_id === c.id && e.day <= 1))) {
        if (f.field === "Previous school") continue;
        if (f.sources.length && f.sources[0].value !== f.platform) bad.push(`${c.id} ${f.field}: first ${f.sources[0].value}, used ${f.platform}`);
        for (const a of f.sources) for (const b of f.sources) if (a.feed === b.feed && a.day === b.day && a.value !== b.value) bad.push(`${c.id} ${f.field}: two ${a.feed} values on day ${a.day}`);
      }
    }
    expect(bad).toEqual([]);
  });
  it("follows a listing the visitor approves, and goes back when the visitor undoes it", async () => {
    const day = DAYS;
    const by = new Map(world.records.map((r) => [r.id, r.fields]));
    const cardOf = async (id: string) => (await rpc<AthleteCard[]>("tpi_cards", day, [id]))[0];
    const items = await queue(day);
    const at = new Map(world.athletes.map((a) => [a.id, a]));
    const it = items.find((i) => by.get(i.record_id)!.height !== at.get(i.candidates[0].athlete_id)!.height)!;
    const id = it.candidates[0].athlete_id;
    const before = await cardOf(id);
    await approve(it.record_id, id);
    expect((await cardOf(id)).height).toBe(by.get(it.record_id)!.height);
    await db.query("delete from decisions");
    expect(await cardOf(id)).toEqual(before);
  });
});

describe("search", () => {
  it("applies the minimum weight", async () => {
    const f = { sport: "Football", position: ["OL"], status: ["portal"] };
    const all = await rpc<AthleteCard[]>("tpi_search", 1, f, 1, 100);
    const heavy = await rpc<AthleteCard[]>("tpi_search", 1, { ...f, weight_min: 300 }, 1, 100);
    expect(heavy.length).toBeGreaterThan(0);
    expect(heavy.map((a) => a.id).sort()).toEqual(all.filter((a) => a.weight >= 300).map((a) => a.id).sort());
    expect(heavy.length).toBeLessThan(all.length);
  });
  it("reads a minimum key stat in the unit that is shown", async () => {
    const guards = await rpc<AthleteCard[]>("tpi_search", 1, { sport: "Basketball", stat_min: 15 }, 1, 500);
    expect(guards.length).toBeGreaterThan(0);
    expect(Math.min(...guards.map((a) => a.stat_value))).toBeGreaterThanOrEqual(150);
    expect(guards.length).toBeLessThan((await rpc<AthleteCard[]>("tpi_search", 1, { sport: "Basketball" }, 1, 500)).length);
  });
});

describe("insights", () => {
  it.each([1, 12, DAYS])("the entries listed by day add up to those who stayed plus those who withdrew on day %i", async (day) => {
    const r = await rpc<{ tot: { entered: number; withdrawn: number }; before: number; byDay: { n: number }[] }>("tpi_insights", day);
    expect(r.tot.withdrawn).toBeGreaterThan(0);
    expect(enteredTotal(r)).toBe(r.tot.entered + r.tot.withdrawn);
  });
});
