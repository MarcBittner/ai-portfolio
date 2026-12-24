import { expect, test } from "vitest";
import { factLine, fromQuery, hours, openLabel, replayLabel, smallLog, toQuery, weekNames } from "./view";
import type { Ask } from "./types";

const ask = (id: string, columns: string[]) => ({ id, columns }) as Ask;
const asks = [ask("support", "week,kind,minutes,message,amount,days_since_charge,sends_since_charge,dispute_open,already_refunded,plan_changed,outcome".split(",")),
  ask("adops", "week,kind,minutes,message,price,clicks_promised,clicks_delivered,bot_clicks,copy_late,outcome".split(","))];

test("a page survives its own address, the opened rule included", () => {
  const page = { ask: "adops", replayed: true, opened: "copy.bots~2500", stops: ["copy", "more"], numbers: { people: "3", limit: "900.5" } };
  expect(fromQuery(toQuery(page), asks)).toEqual(page);
});

test("an unknown or empty address opens the first request", () => {
  expect(fromQuery("?ask=nobody&stops=x", asks)).toEqual({ ask: "support", replayed: false, opened: null, stops: [], numbers: {} });
});

test("weeks read as words", () => {
  expect([weekNames([1, 2, 3]), weekNames([7, 8]), weekNames([4]), weekNames([])]).toEqual(["weeks 1 to 3", "weeks 7 and 8", "week 4", "no weeks"]);
});

test("the two buttons of the guided path name their weeks", () => {
  expect(replayLabel("refund tool", [1, 2, 3, 4, 5, 6])).toBe("Replay the refund tool on weeks 1 to 6");
  expect(openLabel([7, 8])).toBe("Open weeks 7 and 8");
});

test("facts name a yes and leave a no out", () => {
  expect(factLine({ facts: { amount: 1188, dispute_open: true, plan_changed: false } }, { amount: "money", dispute_open: "flag", plan_changed: "flag" }))
    .toBe("amount $1,188, dispute open");
});

test("no minus zero", () => expect(hours(-0.01)).toBe("0 h"));

test("every row of the small log has one value per column", () => {
  for (const a of asks) for (const line of smallLog(a).split("\n")) expect(line.split(",").length, line).toBe(a.columns.length);
});
