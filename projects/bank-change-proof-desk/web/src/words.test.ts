import { describe, expect, it } from "vitest";
import type { Case, Check } from "./api";
import { action, answer, headline, source } from "./words";

const check = (over: Partial<Check>): Check => ({ kind: "confirmation", channel: "mail", result: "confirmed", speaker: "", detail: "", note: "", counts: null, fallen: false, ...over });
const base = { status: "hold", takeovers: ["mail"], checks: [check({}), check({ kind: "name", channel: "Bank data service", result: "timeout" })] } as unknown as Case;

describe("words on the page", () => {
  it("counts good answers only", () => {
    expect(headline(base)).toBe("1 good answer on file, and still not proven.");
  });
  it("does not blame a channel when proof is missing", () => {
    expect(headline({ ...base, takeovers: [] })).toBe("This is not proven yet.");
  });
  it("names a shared account before anything else that is missing", () => {
    expect(headline({ ...base, shared: true })).toBe("Another payee already uses this account.");
  });
  it("calls a timeout a timeout and offers to ask again", () => {
    expect(answer(check({ kind: "name", result: "timeout" }))).toBe("timed out");
    const next = { kind: "name", channel: "service", label: "Bank data service", settles: false, helps: true, why: "" };
    expect(action(next, base.checks)).toBe("Ask again: Bank data service");
    expect(action({ ...next, kind: "confirmation", channel: "x", label: "Office" }, [])).toBe("Contact: Office");
  });
  it("says how a contact got on file", () => {
    expect(source("Mailbox", 1, true, 90)).toBe("changed 1 day ago through: Mailbox");
    expect(source(null, 9999, false, 90)).toBe("no change on record");
  });
});
