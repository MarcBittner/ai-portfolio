import { expect, test } from "vitest";
import type { Item, Report } from "./types";
import { dollars, headline, nextDeadline, toCsv, when } from "./view";

const item = (needed_by: string, kind = "no_project", date_passed = false) =>
  ({ needed_by, date_passed, breaks: [{ kind }] }) as unknown as Item;
const report = (s: object) => ({ unplaced_payments: [], summary: { requests: 5, broken: 0, paid_no_project: 0, ...s } }) as unknown as Report;

test("csv cells with commas and quotes survive", () => {
  expect(toCsv("accounts", [{ account_id: "A", name: 'Smith, "Jo"' }])).toBe('account_id,name\nA,"Smith, ""Jo"""');
});

test("the next deadline skips dates gone by and requests that have a project", () => {
  const list = [item("2026-12-06 10:00", "no_project", true), item("2026-12-07 11:00", "wrong_client"), item("2026-12-09 10:00"), item("2026-12-08 10:00")];
  expect(nextDeadline(list)?.needed_by).toBe("2026-12-08 10:00");
});

test("the headline follows the numbers", () => {
  expect(headline(report({ paid_no_project: 1, broken: 3 }))).toBe("1 client request is paid and has no project.");
  expect(headline(report({ broken: 3 }))).toContain("3 still need work");
  expect(headline(report({}))).toBe("Every request is where it should be.");
  expect(headline({ ...report({}), unplaced_payments: [{ payment_id: "PAY-1" }] })).toBe("1 payment belongs to no request.");
  expect(headline(report({ requests: 0 }))).toBe("No requests loaded yet.");
});

test("money and times read like a person writes them", () => {
  expect(dollars("1234567.50")).toBe("$1,234,567.50");
  expect(when("2026-12-07 13:00", "2026-12-07 09:00")).toBe("today 13:00");
  expect(when("2026-12-09 13:00", "2026-12-07 09:00")).toBe("9 Dec 13:00");
});
