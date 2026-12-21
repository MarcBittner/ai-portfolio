import { test } from "node:test";
import assert from "node:assert/strict";
import { Lab, HttpError } from "../src/store.js";
import { AuditLog } from "../src/audit.js";

const code = (fn) => {
  try {
    fn();
  } catch (e) {
    return e instanceof HttpError ? e.status : -1;
  }
  return 0;
};

test("create numbers entries and records version 1", () => {
  const lab = new Lab();
  const e = lab.create("alice", { title: " Gel run ", body: "lane 1" });
  assert.equal(e.id, "E-00001");
  assert.equal(e.title, "Gel run");
  assert.equal(e.version, 1);
});

test("create validates title and body", () => {
  const lab = new Lab();
  assert.equal(code(() => lab.create("a", { title: "", body: "x" })), 422);
  assert.equal(code(() => lab.create("a", { title: "t", body: 5 })), 422);
  assert.equal(code(() => lab.create("a", { title: "t".repeat(121), body: "x" })), 422);
});

test("revise needs the current version", () => {
  const lab = new Lab();
  const e = lab.create("alice", { title: "t", body: "a" });
  assert.equal(code(() => lab.revise("alice", e.id, undefined, "b")), 428);
  assert.equal(code(() => lab.revise("alice", e.id, "7", "b")), 409);
  assert.equal(lab.revise("alice", e.id, "1", "b").version, 2);
  assert.equal(lab.get(e.id).revisions.length, 2);
});

test("only a different person can witness, and only once", () => {
  const lab = new Lab();
  const e = lab.create("alice", { title: "t", body: "a" });
  assert.equal(code(() => lab.sign("alice", e.id)), 403);
  lab.sign("bob", e.id);
  assert.equal(code(() => lab.sign("carol", e.id)), 409);
});

test("a witnessed entry cannot be revised", () => {
  const lab = new Lab();
  const e = lab.create("alice", { title: "t", body: "a" });
  lab.sign("bob", e.id);
  assert.equal(code(() => lab.revise("alice", e.id, "1", "b")), 423);
});

test("paging walks every entry once and ends with a null cursor", () => {
  const lab = new Lab();
  for (let i = 0; i < 25; i++) lab.create("a", { title: `t${i}`, body: "" });
  const seen = [];
  let cursor = null;
  do {
    const p = lab.page(10, cursor);
    seen.push(...p.items.map((i) => i.id));
    cursor = p.next;
  } while (cursor);
  assert.equal(seen.length, 25);
  assert.equal(new Set(seen).size, 25);
  assert.equal(code(() => lab.page(10, "E-99999")), 400);
});

test("audit chain verifies, and breaks at the edited row", () => {
  const log = new AuditLog();
  for (let i = 0; i < 4; i++) log.append("a", "create", `E-${i}`);
  assert.deepEqual(log.verify(), { ok: true, brokenAt: null, checked: 4 });
  log.events[2].actor = "mallory";
  assert.equal(log.verify().brokenAt, 3);
});

test("audit chain breaks when a row is deleted", () => {
  const log = new AuditLog();
  for (let i = 0; i < 4; i++) log.append("a", "create", `E-${i}`);
  log.events.splice(1, 1);
  assert.equal(log.verify().ok, false);
});
