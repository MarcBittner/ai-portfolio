import { describe, expect, it } from "vitest";
import { applyAnswers } from "../src/shared/answers";
import { carry } from "../src/shared/carry";
import { coversOf, newItems } from "../src/shared/items";
import type { Answer, NewApplication, OldApplication } from "../src/shared/model";
import { juniper, oldApp, person, signed } from "./fixtures";

const start = (old: OldApplication) => carry(old, juniper).app;
const open = (app: NewApplication) => newItems(app, juniper).map((item) => item.id);
const give = (app: NewApplication, ...answers: Answer[]) => {
  const result = applyAnswers(app, answers, juniper);
  if ("error" in result) throw new Error(result.error);
  return result.app;
};
const sign = (app: NewApplication, document: "ACCOUNT_AGREEMENT" | "OWNERSHIP_CERTIFICATE"): Answer => ({
  kind: "sign", document, person: "a", typed_name: "person A", covers: coversOf(document, app, juniper),
});

describe("answers on the new form", () => {
  it("adds a check only when the chosen control person has none", () => {
    const app = start(oldApp({ agreement: signed, people: [person("a", { is_signer: true }), person("c", { is_owner: false, check: null })] }));
    expect(open(give(app, { kind: "control", person: "a" }))).not.toContain("check:a");
    const other = give(app, { kind: "control", person: "c" });
    expect(open(other)).toContain("check:c");
    expect(open(give(other, { kind: "check", person: "c" }))).toEqual(["sign:OWNERSHIP_CERTIFICATE"]);
  });

  it("settles the kind of LLC from the share", () => {
    const app = start(oldApp({ people: [person("a", { is_signer: true, ownership_percent: 0 })] }));
    expect(give(app, { kind: "shares", value: { a: 10_000 } }).structure).toBe("SOLE_MEMBER_LLC");
    expect(give(app, { kind: "shares", value: { a: 6_000 } }).structure).toBe("MULTI_MEMBER_LLC");
  });

  it("refuses shares above 100%, also when the others were carried over", () => {
    const app = start(oldApp({ people: [person("a", { is_signer: true, ownership_percent: 70 }), person("b", { ownership_percent: 0 })] }));
    expect(applyAnswers(app, [{ kind: "shares", value: { b: 3_001 } }], juniper)).toHaveProperty("error");
    expect(open(give(app, { kind: "shares", value: { b: 3_000 } }))).not.toContain("share:b");
  });

  it("does not take a signature on a document that has changed since it was shown", () => {
    const app = give(start(oldApp({ agreement: signed })), { kind: "control", person: "a" });
    const seen = sign(app, "OWNERSHIP_CERTIFICATE");
    const changed = give(app, { kind: "control", person: "b" });
    expect(applyAnswers(changed, [seen], juniper)).toHaveProperty("error");
    expect(open(give(app, seen))).toEqual([]);
  });

  it("reopens the certificate, and nothing else, when a signed fact changes", () => {
    let app = give(start(oldApp({ agreement: signed })), { kind: "control", person: "a" });
    app = give(app, sign(app, "OWNERSHIP_CERTIFICATE"));
    expect(open(give(app, { kind: "control", person: "b" }))).toEqual(["sign:OWNERSHIP_CERTIFICATE"]);
  });

  it("takes a signature only from a signer, typing their own name, once the facts are complete", () => {
    const app = start(oldApp({ agreement: signed }));
    expect(applyAnswers(app, [sign(app, "OWNERSHIP_CERTIFICATE")], juniper)).toHaveProperty("error");
    const ready = give(app, { kind: "control", person: "a" });
    const good = sign(ready, "OWNERSHIP_CERTIFICATE");
    expect(applyAnswers(ready, [{ ...good, person: "b", typed_name: "Person b" } as Answer], juniper)).toHaveProperty("error");
    expect(applyAnswers(ready, [{ ...good, typed_name: "Someone" } as Answer], juniper)).toHaveProperty("error");
  });
});
