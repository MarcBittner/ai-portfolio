import { expect, test } from "vitest";
import type { Problem, Step } from "./types";
import { addUploads, fresh, label, move, says, still, who } from "./view";

const p = (more: Partial<Problem>): Problem => ({
  layer: "Database", text: "x", level: "broken", code: 0, service: "api", release: "previous", where: "GET /a",
  sql: "", line: 1, new: true, before: false, ...more,
});
const step = (problems: Problem[], status: Step["status"]): Step => ({
  id: "a", kind: "start", title: "", why: "", command: "", skip: false, problems, status, at: 0,
});

test("a step moves by one place and never leaves the list", () => {
  expect(move(["a", "b", "c"], 1, 1)).toEqual(["a", "c", "b"]);
  expect(move(["a", "b"], 0, -1)).toEqual(["a", "b"]);
});

test("uploads land on the expected path and strangers are named", () => {
  const got = addUploads({ "flags.json": "old" }, [{ name: "flags.json", text: "new" }, { name: "cat.png", text: "" },
    { name: "migration.up.sql", text: "ALTER" }], ["flags.json", "db/migration.up.sql"]);
  expect(got.files).toEqual({ "flags.json": "new", "db/migration.up.sql": "ALTER" });
  expect(got.strangers).toEqual(["cat.png"]);
});

test("a step counts what fails after it, new or not, and lists new failures apart", () => {
  const s = step([p({}), p({ new: false }), p({ level: "look" }), p({ new: false, before: true })], "broken");
  expect(label(s)).toBe("2 failing");
  expect(fresh(s)).toHaveLength(2);
  expect(still(s)).toHaveLength(1);
  expect(label(step([], "ok"))).toBe("Clean");
});

test("a failure says who, where and the MySQL code", () => {
  expect(who(p({}))).toBe("Old api: GET /a");
  expect(who(p({ where: "start" }))).toBe("api cannot start");
  expect(says(p({ code: 1054, text: "Unknown column" }))).toBe("1054 Unknown column");
});
