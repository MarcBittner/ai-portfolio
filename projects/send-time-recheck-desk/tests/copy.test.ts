import { describe, expect, it } from "vitest";
import { draftCopy, problem, STANDARD } from "../src/server/ai.js";

const good = "Hi! Your {amount} advance is due {due}. Repay in the app. Reply STOP to opt out.";
const env = { LLM_GATEWAY_URL: "http://gateway.invalid" };

describe("message copy", () => {
  it("accepts a draft that passes every check", async () => {
    expect(problem(good)).toBe("");
    const c = await draftCopy(env, async () => ({ text: good, label: "test-model" }));
    expect(c).toMatchObject({ source: "model", label: "test-model", template: good });
  });
  it.each([
    ["Your advance is due {due}. Reply STOP to opt out.", /amount/],
    ["Your {amount} is due {due}.", /STOP/],
    ["Pay $75 {amount} by {due}. Reply STOP to opt out.", /number/],
    ["{amount} due {due}, avoid a late fee. Reply STOP to opt out.", /late fee/],
    ["{amount} due {due}: http://x.co Reply STOP to opt out.", /link/],
    ["{amount} due {due}. See pay.me/x. Reply STOP to opt out.", /link/],
    ["{amount} due {due}. Pay two hundred. Reply STOP to opt out.", /number/],
    ["{amount} due {due} \u{1F600}. Reply STOP to opt out.", /character/],
    ["{amount} due {due}. Do not reply STOP to opt out.", /end with/],
    ["{amount} due {due}. We may take legal action. Reply STOP to opt out.", /legal/],
    [`{amount} {due} Reply STOP ${"a".repeat(160)}`, /160/],
  ])("rejects %s", async (text, why) => {
    expect(problem(text)).toMatch(why);
    const c = await draftCopy(env, async () => ({ text, label: "m" }));
    expect(c).toMatchObject({ source: "rules", template: STANDARD });
  });
  it("straightens curly quotes, which would split the text in two", async () => {
    const text = "\u201cHi\u201d, it\u2019s {amount} due {due}. Reply STOP to opt out.";
    expect(problem(text)).toMatch(/character/);
    const c = await draftCopy(env, async () => ({ text, label: "m" }));
    expect(c).toMatchObject({ source: "model", template: `"Hi", it's {amount} due {due}. Reply STOP to opt out.` });
  });
  it("ships a standard wording that passes its own checks", () => expect(problem(STANDARD)).toBe(""));
  it("falls back when there is no gateway or it fails", async () => {
    expect((await draftCopy({})).checked).toMatch(/No AI model/);
    const c = await draftCopy(env, async () => { throw new Error("down"); });
    expect(c).toMatchObject({ source: "rules", template: STANDARD });
  });
});
