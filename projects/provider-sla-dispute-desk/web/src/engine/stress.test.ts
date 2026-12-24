import { expect, it } from "vitest";
import { load } from "./load";
import { reviewAll } from "./review";
import { SAMPLE_CONTRACT, SAMPLE_HISTORY, SAMPLE_REPORT, SAMPLE_TODAY } from "./sample";

it("reviews a month of thousands of tickets while the reader waits", () => {
  const copies = Array.from({ length: 30 }, (_, i) => i);
  const [hHead, ...h] = SAMPLE_HISTORY.trim().split("\n");
  const [rHead, ...r] = SAMPLE_REPORT.trim().split("\n");
  const many = (rows: string[]) => copies.flatMap((i) => rows.map((x) => x.replace("INC00", `INC${10 + i}`)));
  const start = performance.now();
  const l = load({ contract: SAMPLE_CONTRACT, history: [hHead, ...many(h)].join("\n"), report: [rHead, ...many(r)].join("\n") });
  const reviews = reviewAll(l.contract!, l.history, l.report, () => ({ today: SAMPLE_TODAY, dropped: new Set(), conceded: new Set() }));
  expect(l.history.size).toBeGreaterThan(4000);
  expect(reviews[0].levels[1].contract).toMatchObject({ met: 24 * 30, total: 31 * 30 });
  expect(reviews[0].ladder.length).toBeGreaterThan(5);
  expect(performance.now() - start).toBeLessThan(15_000);
}, 20_000);
