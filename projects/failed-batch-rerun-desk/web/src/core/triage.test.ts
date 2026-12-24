import { describe, expect, it } from "vitest";
import { ReadError, cells, readOthers, readRows } from "./read";
import { atRisk, cause, foundIn, lookupSql, triage } from "./triage";
import { row } from "./testrow";
import type { Row } from "./types";

const groups = (rows: Row[], found: string[] = [], asked: string[] = []) =>
  Object.fromEntries(triage(rows, new Set(found), new Set(asked)).map((i) => [i.key, i.group]));

describe("what to do with a fault", () => {
  it("sorts the known codes", () => {
    expect(groups([row("A", "CONCURRENCY_LIMIT_EXCEEDED"), row("B", "READ_TIMEOUT"), row("C", "DUP_RCRD"), row("D", "USER_ERROR"),
      row("E", "INVALID_LOGIN"), row("F", "RCRD_HAS_BEEN_CHANGED"), row("G", "SOMETHING_NEW")]))
      .toEqual({ A: "busy", B: "lookup", C: "done", D: "data", E: "signin", F: "changed", G: "strange" });
  });
  it("falls back to the HTTP status and the message", () => {
    expect(cause({ code: "", status: 429, message: "" })).toBe("busy");
    expect(cause({ code: "", status: 502, message: "" })).toBe("unknown");
    expect(cause({ code: "CASDK-0033", status: 0, message: "Read timed out" })).toBe("unknown");
    expect(cause({ code: "constructor", status: 400, message: "" })).toBe("strange");
  });
  it("keeps a lost answer open when a later try was refused", () => {
    const rows = [row("A", "READ_TIMEOUT"), row("A", "CONCURRENCY_LIMIT_EXCEEDED", { time: "02:20:00" })];
    const [item] = triage(rows);
    expect(item).toMatchObject({ group: "lookup", attempts: 2 });
    expect(item.reason).toContain("proves nothing");
  });
  it("believes a later answer that the record exists", () => {
    expect(groups([row("A", "READ_TIMEOUT"), row("A", "DUP_RCRD", { time: "02:20:00" })])).toEqual({ A: "done" });
  });
  it("sends a child after its parent, and holds it when the parent is not clear", () => {
    const child = (key: string, parent: string) => row(key, "INVALID_KEY_OR_REF", { record: "invoice", parent });
    expect(groups([row("A", "CONCURRENCY_LIMIT_EXCEEDED"), row("B", "READ_TIMEOUT"), row("C", "USER_ERROR"),
      child("A1", "A"), child("B1", "B"), child("C1", "C"), child("X1", "NOWHERE"), child("C2", "C1")]))
      .toMatchObject({ A1: "after", B1: "held", C1: "held", C2: "held", X1: "orphan" });
  });
  it("settles a lookup: found is done, not found is sent, and the child is free", () => {
    const rows = [row("A", "READ_TIMEOUT"), row("B", "READ_TIMEOUT"), row("A1", "INVALID_KEY_OR_REF", { parent: "A" })];
    expect(groups(rows, ["A"], ["A", "B"])).toEqual({ A: "done", B: "missing", A1: "after" });
  });
  it("gives a circle of parents to a person", () => {
    expect(groups([row("A", "INVALID_KEY_OR_REF", { parent: "B" }), row("B", "INVALID_KEY_OR_REF", { parent: "A" })])).toMatchObject({ A: "strange" });
  });
  it("orders the tries by the clock, also when the hour has one digit", () => {
    expect(triage([row("A", "USER_ERROR", { time: "10:05:00" }), row("A", "CONCURRENCY_LIMIT_EXCEEDED", { time: "9:50:00" })])[0].group).toBe("data");
  });
  it("gives a lost call to a person when the desk has no lookup for that kind of record", () => {
    const [item] = triage([row("V-1", "READ_TIMEOUT", { record: "vendor" })]);
    expect(item).toMatchObject({ action: "person", group: "strange" });
    expect(item.reason).toContain("by hand");
  });
  it("counts only lost calls without an external ID as a risk of booking twice", () => {
    expect(atRisk(triage([row("A", "READ_TIMEOUT"), row("B", "READ_TIMEOUT", { keySent: false })])).map((i) => i.key)).toEqual(["B"]);
  });
});

describe("the lookup", () => {
  it("asks by external ID where one was sent, else by the memo", () => {
    const items = triage([row("SO-1", "READ_TIMEOUT"), row("O'Neil", "READ_TIMEOUT"),
      row("P-1", "READ_TIMEOUT", { record: "customerpayment", keySent: false }), row("Z", "USER_ERROR")]);
    expect(lookupSql(items)).toEqual([
      "SELECT id, externalid FROM transaction WHERE type = 'SalesOrd' AND externalid IN ('SO-1', 'O''Neil')",
      "SELECT id, memo FROM transaction WHERE type = 'CustPymt' AND memo IN ('P-1')"]);
  });
  it("splits after 500 keys", () => {
    expect(lookupSql(triage(Array.from({ length: 1001 }, (_, i) => row(`K${i}`, "READ_TIMEOUT")))).length).toBe(3);
  });
  it("finds keys in a pasted result and ignores the rest", () => {
    const items = triage([row("SO-1", "READ_TIMEOUT"), row("SO-10", "READ_TIMEOUT"), row("SO-2", "USER_ERROR")]);
    expect([...foundIn('id,externalid\n88121,"SO-10"\n88122,SO-2', items)]).toEqual(["SO-10"]);
  });
  it("finds a key that holds a comma or a space", () => {
    const items = triage([row("A, 1", "READ_TIMEOUT"), row("B 2", "READ_TIMEOUT")]);
    expect([...foundIn('id,externalid\n1,"A, 1"\n2,B 2', items)]).toEqual(["A, 1", "B 2"]);
    expect([...foundIn("1\tA, 1\n2\tB 2", items)]).toEqual(["A, 1", "B 2"]);
  });
});

describe("reading what somebody pastes", () => {
  const head = "instance,time,record,key,parent,key_sent,amount,status,code,message\n";
  it("reads quoted cells with commas, quotes and line breaks", () => {
    expect(cells('a,"b, ""c""\nd",e\n\nf').map((c) => [c.line, c.cells])).toEqual([[1, ["a", 'b, "c"\nd', "e"]], [4, ["f"]]]);
  });
  it.each([
    ["", 1, "Missing"], [head, 2, "no failed record"], [`${head}1,2am,salesorder,A,,yes,,429,X,`, 2, "time is"],
    [`${head}1,02:00,salesorder,A,,maybe,,429,X,`, 2, "yes or no"], [`${head}1,02:00,salesorder,A,,yes,,9999,X,`, 2, "HTTP status"],
    [`${head}1,02:00,salesorder,,,yes,,429,X,`, 2, "key is empty"], [`${head}1,02:00,salesorder,A,,yes,ten,429,X,`, 2, "amount"],
    [`${head}1,02:00,"salesorder,A,,yes,,429,X,`, 2, "not closed"],
    [`${head}1,02:00,salesorder,A,,yes,,429,X,\n2,02:00,invoice,A,,yes,,429,X,`, 3, "salesorder and for invoice"],
  ])("names the line that is wrong (%#)", (text, line, says) => {
    try { readRows(text); expect.unreachable(); } catch (e) {
      expect(e).toBeInstanceOf(ReadError);
      expect((e as ReadError).line).toBe(line); expect((e as ReadError).message).toContain(says);
    }
  });
  it("reads the other integrations", () => {
    expect(readOthers("Web store, 5, 3, 00:00, 24:00")).toEqual([{ name: "Web store", calls: 5, seconds: 3, from: 0, to: 86400 }]);
    expect(() => readOthers("Web store, 5, 3, 08:00, 07:00")).toThrow();
    expect(() => readOthers("Web store, 5, 0, 08:00, 09:00")).toThrow();
  });
});
