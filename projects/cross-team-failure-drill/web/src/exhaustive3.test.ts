import { expect, it } from "vitest";
import { compare } from "./testing";

it("the least work is what an exhaustive search finds, seeds 111 to 165", () => {
  const rows = compare(111, 165);
  expect(rows.filter((r) => r.found !== r.truth || !r.passes)).toEqual([]);
  expect(rows.filter((r) => r.truth !== null).length).toBeGreaterThan(1);
}, 60_000);
