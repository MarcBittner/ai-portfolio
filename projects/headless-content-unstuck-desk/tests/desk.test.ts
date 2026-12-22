import { describe, expect, it } from "vitest";
import { deliver, PREVIEW_TOKEN, PUBLIC_TOKEN } from "../lib/content";
import { query } from "../lib/query";
import { problem, sample, template } from "../lib/reply";
import { TICKETS } from "../lib/tickets";
import { loadPage, type Get, type Settings } from "../lib/view";

const get: Get = async (path) => {
  const url = new URL(path, "http://test");
  const slug = url.pathname.replace(/^\/api\/cdn\/stories\/?/, "");
  return deliver(slug || null, query(url.href));
};

const fixes: Record<string, Partial<Settings>> = {
  "draft-404": { token: "preview", version: "draft" },
  relations: { resolve: "featured.posts" },
  language: { language: "de" },
  component: { mapKey: "testimonial" },
  stale: { cv: "latest" },
  "two-levels": { authors: "second-request" },
};

describe.each(TICKETS)("question $id", (t) => {
  it("starts broken", async () => {
    expect(t.passes(await loadPage(t.slug, t.start, get), t.start)).toBe(false);
  });
  it("passes after the fix, with a sample and a reply that names it", async () => {
    const s = { ...t.start, ...fixes[t.id] };
    expect(t.passes(await loadPage(t.slug, s, get), s)).toBe(true);
    expect(sample(t, s).length).toBeGreaterThan(50);
    expect(problem(template(t), t)).toBe("");
  });
});

describe("delivery API", () => {
  const q = (s: string) => query(`http://test/x?${s}`);
  it("refuses a missing token, and drafts on a public token", () => {
    expect(deliver("home", q("")).status).toBe(401);
    expect(deliver("home", q(`token=${PUBLIC_TOKEN}&version=draft`)).status).toBe(401);
    expect(deliver("winter-menu", q(`token=${PREVIEW_TOKEN}&version=draft`)).status).toBe(200);
  });
  it("resolves one level only", () => {
    const reply = deliver("home", q(`token=${PUBLIC_TOKEN}&resolve_relations=featured.posts,post.author`));
    const ids = (reply.body.rels as { uuid: string }[]).map((r) => r.uuid);
    expect(ids).toEqual(["p-2c81", "p-5e40"]);
  });
  it("rejects a reply that invents a link or skips the fix", () => {
    expect(problem("Use resolve_relations, see https://example.com", TICKETS[1])).not.toBe("");
    expect(problem("Try again later", TICKETS[1])).not.toBe("");
  });
});
