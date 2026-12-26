import { describe, expect, it } from "vitest";
import { type Action, actionsFor, effect, inOrder } from "./actions";
import { check, DEFAULTS, type Settings } from "./core/check";
import { addPassage, setKey, trimKeys } from "./core/fixes";
import { SAMPLE } from "./core/sample";

const cut = setKey(trimKeys(SAMPLE), 6, 3);
const offers = (s: Partial<Settings>): Action[] => {
  const r = check(cut, { ...DEFAULTS, ...s });
  const f = r.stops.find((x) => x.id === "shortcut");
  return f ? actionsFor(f, r) : [];
};

describe("what the page offers", () => {
  it("names the rules that would hold a shortcut back, when the words are no longer the cause", () => {
    // The test tricks hit questions 6 and 7 for sure, 1 and 8 half the time, 2 4 5 9 one time in three, 3 never.
    // At 70% (7 of 9) five of those six must hit: (1/4)/81 + 2*(1/4)/81 + 4*(1/4)*(2/3)/27 = 3.4% a try, 6.7% in two. So 70% is not enough.
    expect(offers({ cut: 60 }).map((a) => a.label)).toEqual(["Raise the pass mark to 80%", "Edit the draft here"]);
    // 8 of 9 needed, 0.31% a try: at least 17 tries pass 5%, so ten are still fine
    expect(offers({ tries: 10 })).toEqual([]);
    // 3.4% a try: one try is under the limit of 5%, two are not
    const few = offers({ cut: 70, tries: 10 });
    for (const a of few) if (a.kind === "settings") expect(check(cut, { ...DEFAULTS, cut: 70, tries: 10, ...a.change }).stops.some((f) => f.id === "shortcut")).toBe(false);
    expect(few.some((a) => a.kind === "settings")).toBe(true);
  });
  it("tells what a fix breaks before it is pressed", () => {
    const r = check(cut, DEFAULTS);
    const remove = actionsFor(r.stops.find((f) => f.id === "passage:8")!, r).find((a) => a.label === "Remove the question")!;
    expect(effect(r, remove)).toBe("Fixes 1 of 4, but adds: Objective 3 has 2 questions, needs 3.");
  });
  it("shows the buttons of the guided path, in that order", () => {
    let text = SAMPLE;
    for (const label of ["Cut the explanation out of 7 keys", "Change the key to D", "Draft the missing passage", "The passage is right, keep it", "Remove the sentence", "Take the picture out"]) {
      const r = check(text, DEFAULTS);
      const a = actionsFor(inOrder(r.stops)[0], r)[0];
      expect(a.label).toBe(label);
      if (a.kind === "text") text = a.apply(text);
      else if (a.kind === "passage") text = addPassage(text, a.question);
      if (label.startsWith("Cut")) expect(check(text, DEFAULTS).shortcuts[0].expected.toFixed(1)).toBe("3.7");
    }
    expect(check(text, DEFAULTS).stops).toEqual([]);
  });
  it("puts the shortcut first and offers something for each stop", () => {
    const r = check(SAMPLE, DEFAULTS);
    expect(inOrder(r.stops)[0].id).toBe("shortcut");
    for (const f of r.stops) expect(actionsFor(f, r).length).toBeGreaterThan(0);
  });
});
