import { expect, it } from "vitest";
import { analyse } from "./engine";
import { HOUSE, STORIES, build } from "./sample";

it("seldom ships a change that does nothing", () => {
  const nothing = { ...STORIES[4], signups: 1, change: { ...STORIES[4].change, runCost: 0 } };
  let shipped = 0;
  for (let i = 0; i < 100; i++) if (analyse(build({ ...nothing, seed: 1000 + i }, 4).data, { ...HOUSE, minWin: 0 }, {}).call.kind.startsWith("ship")) shipped++;
  expect(shipped).toBeLessThanOrEqual(12);
}, 60_000);
