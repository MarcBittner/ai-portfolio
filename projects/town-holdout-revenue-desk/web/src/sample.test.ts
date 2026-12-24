import { describe, expect, it } from "vitest";
import { addRows, analyse } from "./engine";
import { HOUSE, STORIES, VAGUE, build, samples } from "./sample";
import type { Job } from "./types";
import { money } from "./words";

const all = samples();
const get = (id: string) => all.find((s) => s.data.change.id === id)!;
const calls = (id: string) => analyse(get(id).data, HOUSE, {}).call;

describe("the sample tests tell the stories the guide promises", () => {
  it("is the same for every visitor and has 600 different towns", () => {
    expect(new Set(all.flatMap((s) => s.data.towns.map((t) => t.town))).size).toBe(600);
    expect(samples()[0].data.rows).toEqual(all[0].data.rows);
  });

  it("holds the first-month offer until the checkout answers are read", () => {
    const { data } = get("first-month-9");
    const before = analyse(data, HOUSE, {});
    expect(before.call).toMatchObject({ kind: "keep-testing", losing: ["full"] });
    expect(before.jobsOpen).toBe(false);
    const read: Record<string, Job> = {};
    for (const [b, text] of Object.entries(data.answers)) {
      const v = VAGUE.slice(0, 17).find((x) => x[1] === text);
      if (v) read[b] = v[0];
    }
    const after = analyse(data, HOUSE, read);
    expect(after.call).toMatchObject({ kind: "ship-part", scope: { towns: "room", jobs: ["steady", "news", "unread"] } });
    expect(money(after.call.value)).toBe("$610k");
  });

  it("ships two changes and keeps testing one", () => {
    expect([calls("flyer-to-listing").kind, calls("results-email").kind, calls("one-tap").kind]).toEqual(["ship", "ship", "keep-testing"]);
  });

  it("stops the bundle once the missing refunds are in", () => {
    const { data, late } = get("bundle");
    expect(calls("bundle").kind).toBe("no-call");
    expect(analyse(addRows(data, late).data, HOUSE, {}).call.kind).toBe("stop");
  });

  it("shows the figures the guide names", () => {
    const at = (id: string) => analyse(get(id).data, HOUSE, {});
    const offer = at("first-month-9");
    expect([Math.round(offer.signups.percent!), money(offer.whole.mean)]).toEqual([193, "−$207k"]);
    expect(at("bundle").faults[0].text).toContain("About 183 refunds are missing");
    expect(money(analyse(addRows(get("bundle").data, get("bundle").late).data, HOUSE, {}).whole.mean)).toBe("−$1.07M");
    const { data } = get("flyer-to-listing");
    expect(data.change.runCost).toBe(4);
    expect(analyse({ ...data, change: { ...data.change, runCost: 200 } }, HOUSE, {}).call.kind).toBe("stop");
  });

  it("gives the flyer change the yearly figure a plain sum over its billing rows gives", () => {
    const { data } = get("flyer-to-listing"), arm = new Map(data.towns.map((t) => [t.town, t.arm]));
    let before = 0, tested = 0, last = 0;
    for (const r of data.rows) {
      const paid = r.cents / 100, net = r.type === "charge" ? paid * (1 - 0.029) - 0.3 : r.type === "refund" ? -paid : -paid - 15;
      const gap = arm.get(r.town) === "change" ? net : -net, month = r.date.slice(5, 7);
      if (month < "08") before += gap; else if (month < "11") tested += gap; else last += gap;
    }
    // Three months once, November nine times, less twelve average months from the two before. 60 pairs stand for 900 towns.
    const year = ((tested + 9 * last - 6 * before) / 60) * 900 - 4 * 12 * 900;
    expect(analyse(data, HOUSE, {}).whole.mean).toBeCloseTo(year, 4);
  });
});
