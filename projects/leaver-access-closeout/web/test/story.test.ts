import { describe, expect, it } from "vitest";
import { analyse, answer, loadFile, pick, sign, tell, type Desk } from "../src/lib/desk";
import { carryOut, freshExports, sampleDesk } from "../src/lib/sample";
import { closingRecord } from "../src/lib/record";
import { script } from "../src/lib/script";

const who = (d: Desk, id: string) => analyse(d).leavers.find((l) => l.person.id === id)!;
const TESSA = "E-1004", MARCUS = "E-1031", MARIA = "E-1019", INES = "E-1012", GRANT = "E-1008";

describe("the sample week", () => {
  const d = sampleDesk();
  it("opens on closed tickets that are not closed", () => {
    expect(Object.fromEntries(analyse(d).leavers.map((l) => [l.person.id, l.verdict]))).toEqual({
      [TESSA]: "open", [MARCUS]: "open", [MARIA]: "unfinished", [INES]: "closed", [GRANT]: "leaving", "@nobody": "unfinished" });
    expect(analyse(d).headline).toEqual({ closedTickets: 4, notClosed: 3, records: 2 });
    expect(analyse(d).leavers[0].person.id).toBe(TESSA);
    expect(who(d, TESSA).paths.filter((p) => p.state === "open").map((p) => p.id).sort()).toEqual([
      "care:t.rourke", "forwards:tessa.rourke@harborvisits.example", "google:tessa.rourke@harborvisits.example",
      "grants:tessa.rourke@harborvisits.example|772045510.apps.example", "grants:tessa.rourke@harborvisits.example|840112233.apps.example", "shared:fax-intake"]);
  });
  it("walks from refusal through a held removal to sign-off", () => {
    let s = pick(d, `${TESSA}/promote:care`, GRANT);
    expect(who(s, TESSA).steps.find((x) => x.act === "promote")!.refusal).toMatch(/20 Nov/);
    s = carryOut(s, TESSA);
    expect(who(freshExports(s), TESSA).steps.map((x) => x.act)).toEqual(["promote", "disable"]);
    s = freshExports(carryOut(pick(s, `${TESSA}/promote:care`, "E-1002"), TESSA));
    expect(who(s, TESSA).paths.filter((p) => p.state !== "closed").map((p) => p.id)).toEqual(["care:t.rourke"]);
    expect(who(s, TESSA).steps.map((x) => x.act)).toEqual(["reassign"]);
    s = freshExports(carryOut(pick(s, `${TESSA}/reassign:care`, "E-1006"), TESSA));
    expect(who(s, TESSA).verdict).toBe("closed");
    expect(sign(s, TESSA, "Robin").error).toMatch(/security lead/);
    s = sign(tell(s, TESSA, true), TESSA, "Robin").desk;
    const rec = closingRecord(s, TESSA);
    expect(rec).toContain("t.rourke");
    expect(rec).toContain("Robin");
    // The shared fax password was changed once; that closes it for Marcus too.
    expect(who(s, MARCUS).paths.find((p) => p.id === "shared:fax-intake")!.state).toBe("closed");
    expect(who(s, MARCUS).verdict).toBe("unfinished");
  });
  it("never marks the offline unencrypted laptop as done", () => {
    const s = freshExports(carryOut(freshExports(d), MARCUS));
    expect(who(s, MARCUS).paths.find((p) => p.system === "devices")!.state).toBe("lingering");
    expect(who(s, MARCUS).verdict).toBe("unfinished");
  });
  it("keeps the active namesake working", () => {
    const s = answer(d, "care:m.santos", "E-1044");
    expect(who(s, MARIA).verdict).toBe("closed");
  });
  it("a planned leaver keeps access until the last day; only the handover runs early", () => {
    let s = pick(pick(d, `${GRANT}/promote:care`, "E-1002"), `${GRANT}/handover:jobs`, "E-1001");
    s = freshExports(carryOut(s, GRANT));
    expect(who(s, GRANT).paths.filter((p) => p.kind === "account").every((p) => p.state === "due")).toBe(true);
    expect(who(s, GRANT).steps.some((x) => x.when === "before")).toBe(false);
  });
  it("two desks do not touch each other", () => {
    const a = sampleDesk(), b = sampleDesk();
    carryOut(a, TESSA);
    expect(a).toEqual(b);
  });
});

describe("the script", () => {
  it("holds the commands in plan order and skips what still needs a person", () => {
    const text = script(sampleDesk(), TESSA);
    expect(text.indexOf("forward off")).toBeGreaterThan(0);
    expect(text.indexOf("forward off")).toBeLessThan(text.indexOf("suspended on"));
    expect(text).toMatch(/# NOT INCLUDED.*Care platform/);
    expect(script(sampleDesk(), GRANT)).not.toMatch(/AccountEnabled/);
  });
  it("a hostile cell cannot leave its quotes", () => {
    const f = sampleDesk().files.devices!;
    const s = loadFile(sampleDesk(), "devices", { ...f, text: f.text.replace("7a10-0002", "a'; Remove-Item C:\\ -Recurse; '\u2019") });
    const text = script(s, TESSA);
    expect(text).toContain("'a''; Remove-Item C:\\ -Recurse; ''\u2019\u2019'");
  });
});
