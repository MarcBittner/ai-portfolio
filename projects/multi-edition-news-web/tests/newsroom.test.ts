import { describe, expect, it } from "vitest";
import { ARTICLES, findArticle, frontPage } from "../lib/content";
import { addCorrection, correctionsFor } from "../lib/corrections";
import { formatDateline } from "../lib/editions";
import { runQuery } from "../lib/graphql";
import { canonicalUrl, hreflang, ldScript, newsArticleLd, newsSitemap, rssFeed } from "../lib/seo";

const flood = ARTICLES.find((a) => a.slug === "coastal-cities-flood-budgets")!;

describe("editions", () => {
  it("orders each front page its own way", () => {
    expect(frontPage("us")[0]!.slug).toBe(flood.slug);
    expect(frontPage("emea")[0]!.slug).toBe("rail-freight-night-corridor");
    expect(frontPage("asia")[0]!.slug).toBe("chip-packaging-capacity");
  });

  it("does not serve a story in an edition that does not carry it", () => {
    expect(findArticle("asia", "libraries-late-hours")).toBeUndefined();
  });

  it("writes datelines in the desk's time zone", () => {
    expect(formatDateline("2026-12-18T13:00:00Z", "us")).toContain("8:00");
    expect(formatDateline("2026-12-18T13:00:00Z", "asia")).toContain("9:00");
  });

  it("points syndicated copies at the home edition and lists alternates", () => {
    expect(canonicalUrl(flood)).toMatch(/\/us\/coastal-cities-flood-budgets$/);
    expect(Object.keys(hreflang(flood))).toEqual(["en-US", "en-GB", "en-SG"]);
    expect(newsSitemap().match(/coastal-cities-flood-budgets/g)).toHaveLength(1);
  });
});

describe("corrections", () => {
  it("appear in structured data and move dateModified", () => {
    expect(newsArticleLd(flood, "us").dateModified).toBe(flood.published);
    addCorrection(flood.slug, 0, new Date("2026-12-20T10:00:00Z"));
    const ld = newsArticleLd(flood, "emea");
    expect(ld.dateModified).toBe("2026-12-20T10:00:00.000Z");
    expect(ld.correction).toHaveLength(1);
  });

  it("accept only listed notes on known articles and stay bounded", () => {
    expect(() => addCorrection("nope", 0)).toThrow();
    expect(() => addCorrection(flood.slug, 99)).toThrow();
    for (let i = 0; i < 6; i++) addCorrection(flood.slug, 1);
    expect(correctionsFor(flood.slug)).toHaveLength(3);
  });
});

describe("platform outputs", () => {
  it("marks opinion as opinion", () => {
    expect(newsArticleLd(ARTICLES.find((a) => a.kind === "opinion")!, "us")["@type"]).toBe("OpinionNewsArticle");
  });

  it("cannot break out of the JSON-LD script element", () => {
    expect(ldScript({ headline: "</script>" })).not.toContain("</script>");
  });

  it("builds an RSS feed per edition", () => {
    expect(rssFeed("asia").match(/<item>/g)).toHaveLength(frontPage("asia").length);
  });

  it("answers GraphQL for an edition and rejects unknown ones", async () => {
    const ok = await runQuery('{ frontPage(edition: "emea", first: 2) { slug canonical } }');
    expect((ok.data as { frontPage: unknown[] }).frontPage).toHaveLength(2);
    const bad = await runQuery('{ frontPage(edition: "mars") { slug } }');
    expect(bad.errors).toHaveLength(1);
  });
});
