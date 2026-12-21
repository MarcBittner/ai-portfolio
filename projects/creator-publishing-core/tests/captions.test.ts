import { describe, expect, it } from "vitest";
import { checkCaption, draftCaption, PLATFORM_LIMITS, rulesCaption } from "../lib/captions";

describe("caption drafting", () => {
  it("uses the template when no model gateway is configured", async () => {
    const out = await draftCaption("Spring launch: new pastel set, 20% off", "x");
    expect(out.caption.length).toBeLessThanOrEqual(PLATFORM_LIMITS.x);
    expect(out.caption).toContain("Spring launch");
    expect(out.source).toContain("gateway not configured");
    expect(out.modelTier).toBeNull();
  });

  it("clamps long template captions to the channel limit", () => {
    const long = "a".repeat(400);
    const caption = rulesCaption(long, "x");
    expect(caption.length).toBe(280);
    expect(caption.endsWith("…")).toBe(true);
  });

  it("flags empty, overlong and JSON-shaped captions", () => {
    expect(checkCaption("", "x")).toBe("caption is empty");
    expect(checkCaption("a".repeat(281), "x")).toContain("allows 280");
    expect(checkCaption('{"caption":"hi"}', "x")).toContain("raw JSON");
    expect(checkCaption("Hello creators", "instagram")).toBeNull();
  });

  it("labels the model that answered and clamps its reply", async () => {
    const out = await draftCaption("Spring drop", "x", async () => ({
      text: "The spring drop lands Friday.",
      model: "qwen2.5-3b",
      tier: "fallback",
    }));
    expect(out.caption).toBe("The spring drop lands Friday.");
    expect(out.source).toContain("qwen2.5-3b");
    expect(out.source).toContain("fallback");
  });

  it("falls back to the template when the gateway is offline or returns junk", async () => {
    const offline = await draftCaption("Spring drop", "instagram", async () => {
      throw new Error("gateway is on its offline tier");
    });
    expect(offline.source).toContain("not used");
    expect(offline.note).toContain("offline tier");
    expect(offline.caption).toContain("Spring drop");

    const junk = await draftCaption("Spring drop", "instagram", async () => ({
      text: '{"caption":"json"}',
      model: "qwen2.5-3b",
      tier: "fallback",
    }));
    expect(junk.note).toContain("raw JSON");
    expect(junk.caption).toContain("Spring drop");
  });
});
