import { afterEach, expect, test, vi } from "vitest";
import { step, type Action, type Decision, type Desk } from "./api";
import { dollars, limit, next, sorted, stamp, title, when } from "./view";

const row = (id: string, action: Action, charge: string, left: number | null) => ({ id, charge, decision: { action, left } as Decision });
const rows = [row("a", "send", "72.00", 9), row("b", "send", "264.00", 9), row("c", "send", "10.00", 1), row("d", "send", "900.00", null), row("e", "done", "148.50", 40)];

test("the nearest filing limit comes first, then the larger amount", () => {
  expect(sorted(rows, "send").map((r) => r.id)).toEqual(["c", "b", "a", "d"]);
});

test("amounts and limits read as words", () => {
  expect(dollars(rows)).toBe("$1,395");
  expect([0, 1, 7, 8, -1].map((left) => limit({ left } as Decision))).toEqual([
    { text: "last day to file", near: true }, { text: "1 day to file", near: true }, { text: "7 days to file", near: true }, { text: "8 days to file", near: false }, { text: "filing limit passed", near: true }]);
  expect(when("2026-03-09T08:05")).toBe("Mar 9, 08:05");
});

test("the headline and the open group follow the next step", () => {
  expect(title(rows)).toBe("4 claims can go out without making a duplicate.");
  expect(next(rows)).toBe("send");
  expect(title([...rows, row("f", "ask", "1.00", 3)])).toBe("1 claim got no answer. Which may go again?");
  expect(title([rows[4]])).toBe("Every claim is with the payer.");
});

test("a date needs its form", () => {
  expect(stamp(" 2026-03-09 08:00 ")).toBe("2026-03-09T08:00");
  expect(stamp("9 March")).toBeNull();
});

afterEach(() => vi.unstubAllGlobals());

test("a desk that the server lost is put back before the step runs", async () => {
  const seen: string[] = [];
  vi.stubGlobal("fetch", async (path: string) => {
    seen.push(path);
    if (path.startsWith("/api/desks/old")) return new Response("{}", { status: 404 });
    return new Response(JSON.stringify({ id: "new" }));
  });
  const got = await step({ id: "old", now: "", claims: [], files: [], log: [], sources: {} } as Desk, "/ask", {});
  expect(seen).toEqual(["/api/desks/old/ask", "/api/desks/restore", "/api/desks/new/ask"]);
  expect(got.desk.id).toBe("new");
});
