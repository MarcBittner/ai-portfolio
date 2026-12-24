import { expect, it } from "vitest";
import { compare } from "./testing";

it("the least work is what an exhaustive search finds, seeds 276 to 330", () => {
  const rows = compare(276, 330);
  expect(rows.filter((r) => r.found !== r.truth || !r.passes)).toEqual([]);
  expect(rows.filter((r) => r.truth !== null).length).toBeGreaterThan(1);
}, 60_000);
