import { describe, expect, it } from "vitest";
import type { Message, Status, View } from "./types";
import { age, author, BUTTON, doubts, headline, inOrder, messageHash, next, place } from "./view";

const msg = (id: string, status: Status, feed?: "support") =>
  ({ id, status, question: feed ? { kind: "feed", feed } : null }) as unknown as Message;
const view = (messages: Message[], late = 0, found = 0, matter = 0): View => ({
  now: "2027-01-12T08:00", messages, answers: [], doubts: { found, matter },
  counts: Object.fromEntries(["ask", "feed", "send", "rep", "no", "sent"].map((s) => [s, messages.filter((m) => m.status === s).length])) as View["counts"],
  feeds: [{ name: "support", label: "Support", synced: "", age_hours: 7.33, limit_hours: 1, late: late > 0, messages: late }],
});

describe("the next step", () => {
  it("is the late feed, then the question, then the send", () => {
    expect(next(view([msg("A", "ask"), msg("B", "feed", "support")], 1))).toMatchObject({ message: "B", feed: "support" });
    expect(next(view([msg("C", "send"), msg("A", "ask")]))).toMatchObject({ message: "A" });
    expect(next(view([msg("C", "send"), msg("D", "no")]))).toMatchObject({ message: "C" });
    expect(next(view([msg("D", "no")]))).toBeNull();
  });
});

it("says how many doubts are asked and how many are not", () => {
  expect(doubts(view([], 0, 7, 3))).toBe("7 doubtful matches between the systems. 3 change an answer, the other 4 do not and are not asked.");
  expect(doubts(view([], 0, 1, 1))).toBe("1 doubtful match between the systems. 1 changes an answer.");
  expect(doubts(view([], 0, 2, 0))).toContain("None of them");
});

it("lists questions first and shows ages in hours and minutes", () => {
  expect(inOrder(view([msg("C", "send"), msg("A", "ask")])).map((m) => m.id)).toEqual(["A", "C"]);
  expect([age(7.33), age(2), age(0.25)]).toEqual(["7 h 20 min", "2 h", "15 min"]);
});

it("names the buttons the way the README does", () => {
  expect([BUTTON.sync("Support"), BUTTON.use("renew"), BUTTON.close("T-NEW-1")])
    .toEqual(["Sync support now", "Use the renewal message instead", "Mark T-NEW-1 closed"]);
});

it("keeps the place in the address, also for an odd id and a broken address", () => {
  expect(place(messageHash("M 1/#data"))).toEqual({ tab: "queue", message: "M 1/#data" });
  expect(place("#data").tab).toBe("data");
  expect(place("#message/%")).toEqual({ tab: "queue", message: "" });
  expect(place("")).toEqual({ tab: "queue", message: "" });
});

it("says when a person changed the text", () => {
  expect(author("a", "a", "template")).toBe("Template text.");
  expect(author("b", "a", "model")).toBe("Model text, edited by you.");
});

it("counts only what has not been sent", () => {
  expect(headline(view([msg("A", "sent"), msg("B", "send"), msg("C", "no")]))).toBe("2 agent messages want to go out. 1 may go now.");
  expect(headline(view([msg("A", "sent")]))).toBe("No agent message is waiting.");
});
