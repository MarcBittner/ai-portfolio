import { describe, expect, it } from "vitest";
import chapter from "../shared/chapter.json";
import { checkChapter } from "../src/core/contract";
import { BUILDS, resolveHandoff } from "../src/core/handoff";
import { releasePlan } from "../src/core/release";

const web = { chapter: 12, page: 3, lang: "es" as const };

describe("partner contract", () => {
  it("accepts the agreed shape", () => expect(checkChapter(chapter).ok).toBe(true));
  it("names a renamed field", () => {
    const changed = structuredClone(chapter) as any;
    changed.pages[0].panels[0] = { scene: "town", altText: "x", en: "a", es: "b" };
    expect(checkChapter(changed)).toEqual({ ok: false, problems: ["pages[0].panels[0].alt: expected text"] });
  });
  it("rejects junk", () => expect(checkChapter(null).ok).toBe(false));
});

describe("handoff", () => {
  const go = (platform: "iOS" | "Android", version: string) => resolveHandoff(web, { platform, version }, null);
  it("keeps page and language on a current build", () => {
    expect(go("iOS", "4.4")).toMatchObject({ where: "app", page: 3, lang: "es" });
    expect(go("iOS", "4.4").link).toContain("page=3&lang=es");
  });
  it("falls back to page 1 on a build that cannot open pages", () => {
    expect(go("iOS", "4.1")).toMatchObject({ where: "app", page: 1, lang: "en" });
    expect(go("iOS", "4.1").link).not.toContain("?");
  });
  it("keeps the reader on the web without link support or an app", () => {
    expect(go("Android", "4.0")).toMatchObject({ where: "web", page: 3 });
    expect(resolveHandoff(web, null, null).where).toBe("web");
  });
  it("does not overwrite a newer place on the phone", () => {
    const device = { platform: "iOS" as const, version: "4.4" };
    expect(resolveHandoff(web, device, { page: 5, readAfterWeb: true }).page).toBe(5);
    expect(resolveHandoff(web, device, { page: 5, readAfterWeb: false }).page).toBe(3);
  });
});

describe("release plan", () => {
  it("has shares that add to 100 per platform", () => {
    for (const p of ["iOS", "Android"]) expect(BUILDS.filter((b) => b.platform === p).reduce((s, b) => s + b.share, 0)).toBe(100);
  });
  it("separates partner work from waiting on updates", () => {
    const at80 = releasePlan(80);
    expect(at80.find((r) => r.id === "openPage")).toMatchObject({ ready: true, coverage: { iOS: 92, Android: 83 } });
    expect(at80.find((r) => r.id === "keepLanguage")).toMatchObject({ ready: false, owner: "Our web team" });
    expect(at80[0]).toMatchObject({ id: "readingEvents", owner: "Partner app team" });
    expect(releasePlan(60).filter((r) => r.ready)).toHaveLength(3);
    expect(releasePlan(95).find((r) => r.id === "openPage")?.ready).toBe(false);
  });
});
