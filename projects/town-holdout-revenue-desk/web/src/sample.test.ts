import { describe, expect, it } from "vitest";
import { addRows, analyse } from "./engine";
import { HOUSE, STORIES, VAGUE, build, samples } from "./sample";
import type { Job } from "./types";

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
  });

  it("ships two changes and keeps testing one", () => {
    expect([calls("flyer-to-listing").kind, calls("results-email").kind, calls("one-tap").kind]).toEqual(["ship", "ship", "keep-testing"]);
  });

  it("stops the bundle once the missing refunds are in", () => {
    const { data, late } = get("bundle");
    expect(calls("bundle").kind).toBe("no-call");
    expect(analyse(addRows(data, late).data, HOUSE, {}).call.kind).toBe("stop");
  });
});
