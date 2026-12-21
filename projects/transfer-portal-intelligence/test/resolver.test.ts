import { resolve, score, type Candidate } from "../lib/resolve";
import { generate } from "../lib/gen";

const cand = (o: Partial<Candidate> & { athlete_id: string }): Candidate => ({
  first: "Marcus", last: "Hallner", sport: "Football", position: "WR", class: "JR", home_town: "Tyler, TX", height: 73, origin_school: "Lakeshore State", ...o,
});
const rec = { first: "Marcus", last: "Hallner", sport: "Football", position: "WR", class: "JR", home_town: "Tyler, TX", height: 73, previous_school: "Lakeshore St." };

describe("entity rules", () => {
  it("links a clear match", () => {
    const r = resolve(rec, [cand({ athlete_id: "a1" })]);
    expect(r.decision).toBe("merge");
    expect(r.athlete_id).toBe("a1");
  });

  it("holds the brother trap: same last name, town and school, different first name", () => {
    const r = resolve(rec, [cand({ athlete_id: "brother", first: "Darnell", class: "SO" })]);
    expect(r.decision).toBe("none");
    expect(score(rec, cand({ athlete_id: "brother", first: "Darnell" })).blocked).toBe("different first name");
  });

  it("never links across sports", () => {
    const r = resolve(rec, [cand({ athlete_id: "hoops", sport: "Basketball", position: "SF" })]);
    expect(r.decision).toBe("none");
  });

  it("does not auto-link two same-name athletes when the listing lacks the evidence to separate them", () => {
    const thin = { ...rec, previous_school: null, home_town: null };
    const r = resolve(thin, [cand({ athlete_id: "a1" }), cand({ athlete_id: "a2", position: "CB", origin_school: "Carver Tech", home_town: "Macon, GA" })]);
    expect(r.decision).toBe("review");
    expect(r.athlete_id).toBeNull();
  });

  it("blocks a namesake at another school when the listing names its previous school", () => {
    const r = resolve(rec, [cand({ athlete_id: "other", origin_school: "Carver Tech", home_town: "Macon, GA" })]);
    expect(r.decision).toBe("none");
  });

  it("sends a nickname with a missing previous school to review, not to a silent link", () => {
    const r = resolve({ ...rec, first: "Marc", previous_school: null }, [cand({ athlete_id: "a1", first: "Marcus" })]);
    expect(r.decision).not.toBe("merge");
  });
});

describe("generated world", () => {
  const w = generate();
  const truthOf = new Map(w.truth.map((t) => [t.record_id, t]));

  it("is deterministic", () => {
    expect(JSON.stringify(generate().links)).toBe(JSON.stringify(w.links));
  });

  it("makes no wrong automatic link", () => {
    const wrong = w.links.filter((l) => truthOf.get(l.record_id)?.athlete_id !== l.athlete_id);
    expect(wrong).toEqual([]);
    expect(w.links.length).toBeGreaterThan(60);
  });

  it("contains each trap kind and every one is held", () => {
    for (const kind of ["brother", "other_sport", "namesake"]) {
      const cases = w.truth.filter((t) => t.trap === kind);
      expect(cases.length).toBeGreaterThan(2);
      for (const c of cases) {
        const link = w.links.find((l) => l.record_id === c.record_id);
        if (link) expect(link.athlete_id).toBe(c.athlete_id);
      }
    }
  });

  it("queues unclear cases for review", () => {
    expect(w.reviews.length).toBeGreaterThan(10);
    const reviewable = w.reviews.filter((r) => truthOf.get(r.record_id)?.athlete_id && r.candidates.some((c) => c.athlete_id === truthOf.get(r.record_id)!.athlete_id));
    expect(reviewable.length).toBeGreaterThan(5);
  });

  it("never links an arrival that has no portal record", () => {
    const linked = new Set(w.links.map((l) => l.record_id));
    for (const t of w.truth.filter((x) => x.trap === "not_in_portal")) expect(linked.has(t.record_id)).toBe(false);
  });
});
