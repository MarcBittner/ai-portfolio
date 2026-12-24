import { describe, expect, it } from "vitest";
declare const process: { env: Record<string, string | undefined> };
import { saferWording } from "./claims";
import { parseFeatures, parseRequests, parseResults, parseRows } from "./csv";
import { handover, mondayNote } from "./handover";
import { buildPlan, costsOfYes } from "./plan";
import { readResult } from "./results";
import { LOUD_REQUEST, SAMPLE_FEATURES, SAMPLE_REQUESTS, SAMPLE_RESULTS, SAMPLE_ROWS, SAMPLE_SETTINGS } from "./sample";
import type { Desk } from "./types";
import { changes, why } from "./view";

const start = (): Desk => ({ rows: parseRows(SAMPLE_ROWS), features: parseFeatures(SAMPLE_FEATURES), requests: parseRequests(SAMPLE_REQUESTS), settings: structuredClone(SAMPLE_SETTINGS), learned: [] });
const find = (d: Desk, t: string) => buildPlan(d).entries.find((e) => e.title.includes(t))!;
const say = (d: Desk) => { const p = buildPlan(d), c = costsOfYes(d); if (process.env.SHOW) console.log(p.entries.map((e) => `${e.rank} ${e.status} ${e.title} | ${Math.round(e.visits)} v $${Math.round(e.value)} | ${why(e, p, c[e.id], d)}`).join("\n"), p.value, p.used, p.heldValue, p.nextDay); return p; };

describe("the sample month, step by step", () => {
  it("ranks the loud request low, frees the held page and learns from a result", () => {
    const d = start(), p0 = say(d);
    d.requests.push({ ...parseRequests(LOUD_REQUEST)[0], id: "loud" });
    const p1 = say(d), loud = find(d, "video series");
    expect(loud.status).toBe("wait");
    expect(why(loud, p1, costsOfYes(d).loud, d)).toMatch(/99\.\d% of these clicks.*costs \$[\d,]+ and pushes out/);
    expect(changes(p0, p1)[0]).toMatch(/enters at number/);

    const berberine = d.requests.find((r) => r.title.includes("berberine"))!;
    expect(find(d, "berberine").status).toBe("held");
    berberine.wording = saferWording(berberine.wording, true);
    const p2 = say(d);
    expect(p2.entries[0].title).toMatch(/berberine/);
    expect(changes(p1, p2).join(" ")).toMatch(/Into the month: "Rewrite the berberine.*Out of the month/);

    const hydration = parseResults(SAMPLE_RESULTS).find((s) => s.change.includes("hydration"))!, r = readResult(hydration);
    expect(r.total).toBeLessThan(0);
    expect(r.verdict).toBe("worked");
    d.learned.push({ change: hydration.change, kind: hydration.kind, ratio: r.ratio });
    const p3 = say(d);
    expect(changes(p2, p3).join(" ")).toMatch(/Into the month: .*vitamin D3/);
  });
  it("refuses the article the site already has and batches the three small titles", () => {
    const d = start(), p = buildPlan(d);
    expect(find(d, "New article").status).toBe("none");
    expect(find(d, "Batch of 3").days.seo).toBe(2);
    expect(mondayNote(p, (e) => why(e, p, costsOfYes(d)[e.id], d))).toMatch(/Held by the claims check/);
  });
  it("writes a handover with a test for done, an outcome and a reading date", () => {
    const d = start(), text = handover(find(d, "Fix the canonical"), d);
    for (const part of ["Done when", "canonical in the served HTML", "more non-branded visits a month", "from week 4 after launch"]) expect(text).toContain(part);
    expect(handover(find(d, "berberine"), d)).toContain("HELD");
  });
  it("answers quickly at the limits", () => {
    const d = start();
    d.requests = Array.from({ length: 40 }, (_, i) => ({ ...d.requests[i % 14], id: `x${i}`, wording: "" }));
    d.settings.capacity = { dev: 30, content: 30, seo: 30 };
    const t = performance.now(); buildPlan(d); costsOfYes(d);
    if (process.env.SHOW) console.log("ms", performance.now() - t);
    expect(performance.now() - t).toBeLessThan(6000);
  });
});
