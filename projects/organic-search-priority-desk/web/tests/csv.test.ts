import { describe, expect, it } from "vitest";
import { parseExport, parseRevenue, parseTracker } from "../src/core/csv";

describe("Search Console rows", () => {
  it("reads quoted queries, thousands, percent signs and other column names", () => {
    const { rows } = parseExport('\uFEFFLanding page,Top queries,Clicks,Impressions,CTR,Average position\r\nhttps://A.example/learn/x#part,"salt, water","1,200","24,000",5%,3.4\r\n');
    expect(rows).toEqual([{ page: "a.example/learn/x", query: "salt, water", clicks: 1200, impressions: 24000, position: 3.4 }]);
  });
  it("adds up split rows and weights position by impressions", () => {
    const { rows } = parseExport("page\tquery\tclicks\timpressions\tposition\n/a#one\tq\t1\t100\t2\n/a\tq\t2\t300\t6");
    expect(rows).toEqual([{ page: "/a", query: "q", clicks: 3, impressions: 400, position: 5 }]);
  });
  it("reads semicolon files with decimal commas", () => {
    expect(parseExport("page;query;clicks;impressions;position\n/a;q;1;100;4,5").rows[0].position).toBe(4.5);
  });
  it("says what is wrong with an export that has no page column", () => {
    expect(() => parseExport("Top queries,Clicks,Impressions,CTR,Position\nq,1,2,50%,1")).toThrow(/page/i);
    expect(() => parseExport("")).toThrow(/empty/i);
  });
  it("skips bad rows with the line and the reason", () => {
    const r = parseExport("page,query,clicks,impressions,position\n/a,q,5,2,1\n/b,q,x,2,1\n/c,q,1,2,0\n/d,q,1,20,3");
    expect(r.rows.map((x) => x.page)).toEqual(["/d"]);
    expect(r.skipped).toHaveLength(3);
    expect(r.skipped[0]).toMatch(/line 2/i);
  });
  it("counts the days when there is a date column", () => {
    expect(parseExport("date,page,query,clicks,impressions,position\n2026-11-01,/a,q,1,10,1\n2026-11-02,/a,q,1,10,1").days).toBe(2);
  });
});

it("reads the answer tracker and refuses an unknown mark", () => {
  const t = parseTracker("query,aio_before,aio_now,chatgpt,perplexity,gemini\nSalt,none,shown,cited,not cited,\nx,none,maybe,,,");
  expect(t.rows).toEqual([{ query: "salt", before: "none", now: "shown", chatgpt: true, perplexity: false, gemini: null }]);
  expect(t.skipped[0]).toMatch(/maybe/);
});

it("reads shop revenue", () => {
  expect(parseRevenue("page,sessions,revenue\n/products/a,200,$500.50").rows).toEqual([{ page: "/products/a", sessions: 200, revenue: 500.5 }]);
});
