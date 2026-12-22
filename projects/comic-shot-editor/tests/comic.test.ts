import { describe, expect, it } from "vitest";
import { PUT } from "@/app/api/comic/route";
import { renderPanel, wrap } from "@/lib/render";
import { SAMPLE } from "@/lib/sample";
import { NotPublishable, StaleRevision, openStore } from "@/lib/store";
import { InvalidComic, parseComic, review } from "@/lib/validate";

const clone = () => structuredClone(SAMPLE);

describe("saving", () => {
  it("refuses a stale save and keeps the newer work", () => {
    const s = openStore(":memory:");
    s.save(1, { ...clone(), title: "Theirs" });
    expect(() => s.save(1, { ...clone(), title: "Mine" })).toThrow(StaleRevision);
    expect(s.draft()).toMatchObject({ revision: 2, comic: { title: "Theirs" } });
  });

  it("stores only known fields and rejects unknown values", () => {
    expect(parseComic({ ...clone(), admin: true })).not.toHaveProperty("admin");
    const bad = clone() as unknown as { panels: { shot: string }[] };
    bad.panels[0].shot = "drone";
    expect(() => parseComic(bad)).toThrow(InvalidComic);
  });
});

describe("publishing", () => {
  it("publishes a revision once and never changes the episode", () => {
    const s = openStore(":memory:");
    expect(s.publish(1).created).toBe(true);
    expect(s.publish(1)).toMatchObject({ created: false, episode: { number: 1 } });
    s.save(1, { ...clone(), title: "Rewritten" });
    expect(s.episodes()[0].comic.title).toBe(SAMPLE.title);
  });

  it("blocks a speaker who is not in the shot", () => {
    const s = openStore(":memory:");
    const comic = clone();
    comic.panels[1].lines[0].who = "byte";
    s.save(1, comic);
    expect(() => s.publish(2)).toThrow(NotPublishable);
    expect(s.episodes()).toHaveLength(0);
  });

  it("warns about long bubbles without blocking", () => {
    const comic = clone();
    comic.panels[0].lines[0].text = "very ".repeat(30);
    expect(review(comic).map((i) => i.level)).toEqual(["warning"]);
  });
});

describe("rendering", () => {
  it("escapes dialogue", () => {
    const panel = clone().panels[0];
    panel.lines[0].text = "<script>alert(1)</script>";
    expect(renderPanel(panel, "x")).not.toContain("<script>");
  });

  it("changes framing with the shot", () => {
    const panel = clone().panels[0];
    expect(renderPanel(panel, "x")).not.toBe(renderPanel({ ...panel, shot: "close" }, "x"));
  });

  it("wraps long words", () => {
    expect(wrap("a".repeat(50), 22).every((r) => r.length <= 22)).toBe(true);
  });
});

describe("api", () => {
  it("answers 400 and 409", async () => {
    process.env.COMIC_DB = ":memory:";
    const put = (body: string) => PUT(new Request("http://x/api/comic", { method: "PUT", body }));
    expect((await put("nope")).status).toBe(400);
    expect((await put(JSON.stringify({ baseRevision: 99, comic: SAMPLE }))).status).toBe(409);
  });
});
