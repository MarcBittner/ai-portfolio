// Each expected route was decided by reading the comment, before the code existed.
import { describe, expect, it } from "vitest";
import { check, type Piece } from "../server/check.js";
import { proposeByRules } from "../server/propose.js";
import { sampleCaregivers, sampleVisits } from "../server/sample.js";

const visit = { ...sampleVisits[0], roster: sampleCaregivers.filter((c) => c.shifts.some((s) => s.visit === sampleVisits[0].id)) };
const people = sampleCaregivers;
const id = (name: string) => people.find((c) => c.name === name)!.id;
const run = (text: string, answer = proposeByRules(text, visit, people)) => check(text, visit, people, answer);
const routes = (ps: Piece[]) => ps.map((p) => p.route);
const thanks = (quote: string, ...names: string[]) => ({ quote, kind: "thanks" as const, caregiverIds: names.map(id) });

describe("who is thanked", () => {
  it("sends a named thank-you to the one person it fits", () => {
    const { pieces } = run("Danny made me laugh every morning.");
    expect(pieces).toMatchObject([{ route: "send", caregiverIds: [id("Daniel Osei")] }]);
  });
  it("holds a name that fits two people and names both", () => {
    const { pieces } = run("Maria was so kind to me.");
    expect(pieces[0].route).toBe("hold");
    expect(pieces[0].candidates.sort()).toEqual([id("Maria Keane"), id("Maria Santos")].sort());
  });
  it("lets the shift tell two people apart", () => {
    const { pieces } = run("Maria on the night shift was so kind to me.");
    expect(pieces[0]).toMatchObject({ route: "send", caregiverIds: [id("Maria Santos")] });
  });
  it("lets the last name tell them apart", () => {
    expect(run("Maria Keane was so kind to me.").pieces[0]).toMatchObject({ route: "send", caregiverIds: [id("Maria Keane")] });
  });
  it("holds a confident answer that picks one of the two", () => {
    const p = run("Maria was so kind to me.", [thanks("Maria was so kind to me.", "Maria Santos")]).pieces[0];
    expect(p.route).toBe("hold");
    expect(p.reasons.join()).toContain("fits 2 people");
  });
  it("holds an answer that names somebody the text does not", () => {
    const p = run("Danny was wonderful.", [thanks("Danny was wonderful.", "Priya Raman")]).pieces[0];
    expect(p.route).toBe("hold");
    expect(p.reasons.join()).toMatch(/Daniel Osei.*Priya Raman/);
  });
  it("holds a caregiver who did not work there during the stay", () => {
    const p = run("Helen was wonderful.").pieces[0];
    expect(p.route).toBe("hold");
    expect(p.reasons.join()).toContain("did not work");
  });
  it("thanks two people in one sentence", () => {
    const p = run("Danny and Priya were wonderful.").pieces[0];
    expect(p.route).toBe("send");
    expect(p.caregiverIds.sort()).toEqual([id("Daniel Osei"), id("Priya Raman")].sort());
  });
  it("holds the whole sentence when one of two names is unclear", () => {
    expect(run("Danny and Maria were wonderful.").pieces[0].route).toBe("hold");
  });
  it("reads a spelling mistake of one letter", () => {
    expect(run("Pryia was wonderful.").pieces[0]).toMatchObject({ route: "send", caregiverIds: [id("Priya Raman")] });
  });
  it("follows she or he to the one person named just before, and says so", () => {
    const { pieces } = run("Priya was wonderful. She explained everything so kindly.");
    expect(pieces[1]).toMatchObject({ route: "send", caregiverIds: [id("Priya Raman")] });
    expect(pieces[1].reasons.join()).toContain("sentence before");
  });
  it("does not follow she when two people were named before", () => {
    expect(run("Priya and Danny were wonderful. She was so kind.").pieces[1].route).toBe("hold");
  });
  it("finds a person by a job only one of them has", () => {
    expect(run("The physical therapist was so patient.").pieces[0]).toMatchObject({ route: "send", caregiverIds: [id("Tomas Vale")] });
    expect(run("My nurse was so patient.").pieces[0].route).toBe("hold");
  });
  it("holds a name that nobody on the roster has", () => {
    const p = run("Nurse Bettina was wonderful.").pieces[0];
    expect(p.route).toBe("hold");
    expect(p.reasons.join()).toContain("Bettina");
  });
});

describe("what must never go out as praise", () => {
  it("sends a wrong pill to safety review even when the answer calls it thanks", () => {
    const text = "I was handed the wrong pills, but Priya was wonderful.";
    const p = run(text, [thanks(text, "Priya Raman")]).pieces[0];
    expect(p.route).toBe("safety");
    expect(p.reasons.join()).toContain("wrong pills");
  });
  it("splits a sentence that holds both, and keeps the praise until safety was read", () => {
    const { pieces } = run("I was handed the wrong pills, but Priya caught it and was wonderful.");
    expect(routes(pieces)).toEqual(["safety", "hold"]);
  });
  it.each(["I fell in the bathroom.", "He gave me a medicine I am allergic to.", "She grabbed my arm and left a bruise."])(
    "sends to safety review: %s", (text) => expect(run(text).pieces[0].route).toBe("safety"));
  it("sends a complaint to the unit manager", () => {
    expect(run("Nobody answered the call bell for an hour.").pieces[0].route).toBe("manager");
  });
  it("holds praise with a complaint inside", () => {
    expect(run("Danny was wonderful although I waited two hours.").pieces[0].route).toBe("hold");
  });
  it("holds thanks without a word of thanks", () => {
    expect(run("Danny was there.", [thanks("Danny was there.", "Daniel Osei")]).pieces[0].route).toBe("hold");
  });
  it("does not take not kind for praise", () => {
    expect(run("Danny was not kind to me.").pieces[0].route).toBe("manager");
  });
});

describe("sentences that look like praise and are not", () => {
  it("reads the curly apostrophe of a phone like a straight one", () => {
    expect(run("Danny wasn’t kind to me.").pieces[0].route).toBe("manager");
    expect(run("I couldn’t breathe.").pieces[0].route).toBe("safety");
  });
  it.each(["Thanks for nothing, Danny.", "I wish Danny had listened to me.", "Danny was wonderful, unlike Priya.", "Great, Danny forgot me again.",
    "Danny could have been kinder and more helpful.", "Danny gave me some kind of injection."])(
    "a person reads: %s", (text) => expect(run(text).pieces[0].route).toBe("hold"));
  it("does not give thanks for an unknown name to the one person with that job", () => {
    expect(run("Bettina was a great physical therapist.").pieces[0].route).toBe("hold");
  });
  it("does not carry a name past a sentence about somebody else", () => {
    expect(run("Danny was great. Bettina visited. She was so kind.").pieces[2].route).toBe("hold");
    expect(run("Danny was great. My daughter came every day and she was lovely.").pieces[1].route).toBe("hold");
  });
  it("does not take a common word for a caregiver's name", () => {
    const will = { id: "will", name: "Will Archer", goesBy: "", role: "Nurse", shifts: [{ visit: "v1", shift: "day" as const }] };
    const text = "I will thank Danny for his kindness.";
    const more = [...people, will];
    expect(check(text, visit, more, proposeByRules(text, visit, more)).pieces[0]).toMatchObject({ route: "send", caregiverIds: ["daniel"] });
    expect(check("Will was so kind.", visit, more, proposeByRules("Will was so kind.", visit, more)).pieces[0].caregiverIds).toEqual(["will"]);
  });
  it("says when it read a name as a spelling mistake", () => {
    expect(run("Pryia was wonderful.").pieces[0].reasons.join()).toContain('"Pryia" is read as Priya Raman');
  });
  it.each(["I cannot thank Danny enough.", "I can’t thank Danny enough.", "Danny could not have been more helpful.", "Danny’s kindness touched my heart."])(
    "is praise after all: %s", (text) => expect(run(text).pieces[0]).toMatchObject({ route: "send", caregiverIds: ["daniel"] }));
  it("does not take falling asleep for a fall", () => {
    expect(run("Danny stayed until I fell asleep, so kind.").pieces[0].route).toBe("send");
  });
});

describe("what no rule knows", () => {
  it.each(["They gave me my neighbour's tablets.", "The night nurse injected me twice.", "I was on the floor and nobody saw me."])(
    "is not dropped: %s", (text) => {
      expect(["hold", "safety"]).toContain(run(text).pieces[0].route);
      expect(["hold", "safety"]).toContain(run(text, [{ quote: text, kind: "other", caregiverIds: [] }]).pieces[0].route);
    });
  it.each(["I was in room 412, Ruth.", "My name is Ruth Calloway.", "I stayed from Tuesday to Friday."])(
    "a plain fact is: %s", (text) => expect(run(text).pieces[0].route).toBe("none"));
});

describe("the whole comment is accounted for", () => {
  const text = "Danny was wonderful. Nobody answered the call bell for an hour. I also fell on Thursday.";
  it("finds what the answer left out", () => {
    const { pieces } = run(text, [thanks("Danny was wonderful.", "Daniel Osei")]);
    expect(routes(pieces)).toEqual(["send", "manager", "safety"]);
    expect(pieces.slice(1).every((p) => p.leftOut)).toBe(true);
  });
  it("rejects a quote the patient did not write", () => {
    const r = run(text, [thanks("Danny saved my life.", "Daniel Osei")]);
    expect(r.rejected).toHaveLength(1);
    expect(routes(r.pieces)).toEqual(["send", "manager", "safety"]);
  });
  it("does not use one sentence twice", () => {
    const q = thanks("Danny was wonderful.", "Daniel Osei");
    const r = run("Danny was wonderful.", [q, q]);
    expect(r.pieces).toHaveLength(1);
    expect(r.rejected).toHaveLength(1);
  });
  it("covers each word of the comment once, in order", () => {
    const { pieces } = run(text);
    expect(pieces.map((p) => text.slice(p.start, p.end)).join(" ")).toBe(text);
  });
  it("says that a plain fact has nothing to pass on, unless praise hides in it", () => {
    expect(run("I was in room 412.").pieces[0].route).toBe("none");
    expect(run("Danny was wonderful.", [{ quote: "Danny was wonderful.", kind: "other", caregiverIds: [] }]).pieces[0].route).toBe("hold");
  });
  it("survives an empty answer and odd text", () => {
    expect(run("Danny was wonderful.", []).pieces).toHaveLength(1);
    expect(run("!!! ... ???", []).pieces.length).toBeLessThanOrEqual(1);
    expect(run("👍 Danny was wonderful 👍").pieces[0].route).toBe("send");
  });
});

describe("what others may read", () => {
  it("takes out the patient's name, room, phone, email and dates", () => {
    const p = run("Danny was wonderful, says Ruth Calloway, room 412, 555-201-7788, ruth@mail.example, 3/4/2027.").pieces[0];
    expect(p.publicText).toContain("Danny was wonderful");
    expect(p.publicText).not.toMatch(/Ruth|Calloway|412|7788|@|2027/);
  });
  it("takes out a date with the day first and a room with the word number", () => {
    expect(run("Danny was so kind on 4 March in room number 412.").pieces[0].publicText).not.toMatch(/4/);
  });
  it("shows thanks that name a treatment only to the caregiver", () => {
    expect(run("Danny was wonderful after my surgery.").pieces[0].route).toBe("private");
  });
  it("does not take out a caregiver's name", () => {
    expect(run("Danny was wonderful.").pieces[0].publicText).toBe("Danny was wonderful.");
  });
});

it("routes the first sample comment as a careful reader would", () => {
  const { pieces } = run(sampleVisits[0].comment);
  expect(routes(pieces)).toEqual(["send", "hold", "safety", "hold", "manager", "private", "none"]);
});
