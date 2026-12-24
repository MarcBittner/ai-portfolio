import { expect, it } from "vitest";
import { advise } from "./advise";
import { productNote } from "./note";
import { sample } from "./sample";

it("tells product what holds, what moves and what the team changes", () => {
  const p = sample();
  p.people[0].away = [2];
  const text = productNote(p, advise(p).moves);
  expect(text).toContain("Holds: Reroute when a driver drops out, Thu.");
  expect(text).toContain("Moves: Live arrival window, from Fri to next Tue.");
  expect(text).toContain("Send #425 back to Caleb");
});
it("says so when a promise is on hold, and when technical health pays for it", () => {
  const text = productNote(sample(), [{ kind: "order" }, { kind: "hold", promise: "geocoder" }]);
  expect(text).toContain("On hold: Retire the old address lookup.");
  expect(text).toContain("technical health");
});
