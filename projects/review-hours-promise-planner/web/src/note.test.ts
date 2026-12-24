import { expect, it } from "vitest";
import { advise } from "./advise";
import { change, person, plan, promised } from "./fixtures";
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

it("does not give a landing day to work that nobody may approve", () => {
  const p = plan({
    people: [person("owner", 120, ["core"])], promises: [promised("P", 4)],
    changes: [change("a", { author: "owner", promise: "P" })],
  });
  expect(productNote(p, [])).toContain("Stuck: P. Nobody may approve part of it yet.");
  expect(productNote(p, [])).not.toContain("after next Fri");
});
