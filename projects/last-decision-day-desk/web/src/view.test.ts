import { expect, test } from "vitest";
import { sample } from "./sample";
import { causeText, headline, lostSince, message, picture, report, type State, whyNot } from "./view";

const state = (x: Partial<State> = {}): State => ({ plan: sample(), events: [], today: 0, lost: [], ...x });
const flat = (t: string) => t.replace(/\u00a0/g, " ");

test("the first screen names the problem, the way out and the first deadline", () => {
  const s = state();
  const h = headline(s, picture(s));
  expect(h.title).toBe("8 of 10 initiatives report green. 5 will miss their date.");
  expect(flat(h.sub)).toBe("4 can still be saved, with 4 decisions. The first is due by Wed 13 Jan.");
});

test("a week later the first decision is lost and the others are not", () => {
  const s = state({ today: 5 });
  const p = picture(s);
  expect(p.slipping.map((i) => i.id)).toContain("coding-agents");
  expect(lostSince(state(), s).map((t) => t.replace(/\u00a0/g, " "))).toEqual([
    "Coding agents for all engineers can no longer be on time. The last day was Wed 13 Jan: lend the spare reviewer to the review of agent access.",
    "Job notes by voice can no longer be on time. The last day was Thu 14 Jan: book an outside reviewer for the recordings.",
  ]);
  // Help still shortens the first one, and the page must not call that a saved date.
  const ask = p.asks.find((a) => a.option.id === "lend-access")!;
  expect(ask.holds).toBe(false);
  expect(flat(headline(s, p).sub)).toBe("2 can still be saved and 2 made less late, with 4 decisions. The first is due today.");
  expect(p.saved.map((i) => i.id)).toEqual(expect.arrayContaining(["booking-assistant", "tee-pricing"]));
});

test("a taken decision leaves the list and keeps its launch on time a week later", () => {
  const s = state({ events: [{ kind: "decide", option: "lend-access", day: 0 }], today: 5 });
  const p = picture(s);
  expect(p.late.get("coding-agents")!).toBeLessThanOrEqual(0);
  expect(p.asks.map((a) => a.option.id)).not.toContain("lend-access");
});

test("the cause is named with the unit that holds it, also when it is another one", () => {
  const s = state();
  const i = s.plan.initiatives.find((x) => x.id === "booking-assistant")!;
  expect(causeText(s, i)).toBe('Platform needs 6 more days for "Spending limits per product", part of Shared model gateway.');
});

test("options that are not asked for say why", () => {
  const s = state(), p = picture(s);
  const say = (id: string) => whyNot(s, p, s.plan.options.find((o) => o.id === id)!);
  expect(say("lend-voice")).toContain("the spare security reviewer");
  expect(say("fewer-machines")).toBe("It costs $60k and avoids $16k of delay. Better to give the new date.");
  expect(say("booking-articles")).toContain("does not move a launch");
});

test("the message and the report carry the date and the decider", () => {
  const s = state(), p = picture(s);
  expect(message(s, p.asks[0])).toContain("by Wed 13 Jan: lend the spare reviewer");
  expect(report(s, p)).toContain("- Machine fault alerts: Fri 29 Jan becomes Thu 4 Feb.");
});

test("when the dates are past, the page says so and asks for nothing new", () => {
  const s = state({ today: 25 }), p = picture(s), h = headline(s, p);
  expect(h.title).toBe("8 of 10 initiatives report green. 5 missed their date.");
  expect(h.sub).toBe("All of them have launched, late.");
  expect(p.slipping).toEqual([]);
  expect(report(s, p)).not.toContain("New dates to give now");
});
