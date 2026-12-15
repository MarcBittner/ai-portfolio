import { describe, expect, it } from "vitest";
import { curlSnippet, endpoint, pythonSnippet } from "./snippets";

const order = { tier: "gold", total: 750, region: "east", promo: "none" };

describe("snippets", () => {
  it("names the versioned endpoint", () => {
    expect(endpoint(4)).toBe("/decisions/discounts/v4");
  });

  it("builds a curl that posts the order", () => {
    const s = curlSnippet("https://x.example", 4, order);
    expect(s).toContain("curl -X POST https://x.example/decisions/discounts/v4");
    expect(s).toContain('"tier":"gold"');
  });

  it("builds a python call for the same endpoint", () => {
    const s = pythonSnippet("https://x.example", 4, order);
    expect(s).toContain('base_url="https://x.example"');
    expect(s).toContain("decide(4, ");
  });
});
