import { afterEach, describe, expect, it, vi } from "vitest";

const LINE = '{"lines":[{"description":"bracket","sku":"BRK-200","quantity":2,"unit":"ea","unitPrice":4.2,"extension":8.4,"confidence":0.9,"sourceQuote":"BRK-200"}]}';

async function load(url: string) {
  vi.resetModules();
  vi.stubEnv("LLM_GATEWAY_URL", url);
  vi.stubEnv("OLLAMA_BASE_URL", "http://127.0.0.1:9");
  return import("../convex/lib/llm");
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("gateway tier", () => {
  it("answers ahead of the deterministic fallback and labels the tier", async () => {
    vi.stubGlobal("fetch", vi.fn(async (u: string) =>
      String(u).includes("/api/tags")
        ? new Response("", { status: 500 })
        : new Response(JSON.stringify({
            choices: [{ message: { content: LINE } }],
            model: "qwen2.5-3b-instruct", x_tier: "fallback", x_label: "small CPU model",
          }), { status: 200 })));
    const { extractLineItems } = await load("https://gw.example");
    const r = await extractLineItems("BRK-200 | bracket | 2 | ea | 4.20 | 8.40");
    expect(r.provider).toBe("gateway");
    expect(r.model).toBe("fallback: qwen2.5-3b-instruct (small CPU model)");
    expect(r.lines[0].sku).toBe("BRK-200");
  });

  it("offline tier falls through to the deterministic parser", async () => {
    vi.stubGlobal("fetch", vi.fn(async (u: string) =>
      String(u).includes("/api/tags")
        ? new Response("", { status: 500 })
        : new Response(JSON.stringify({
            choices: [{ message: { content: "x" } }], model: "m", x_tier: "offline",
          }), { status: 200 })));
    const { extractLineItems } = await load("https://gw.example");
    const r = await extractLineItems("BRK-200 | bracket | 2 | ea | 4.20 | 8.40");
    expect(r.provider).toBe("mock");
  });

  it("no gateway url keeps the old chain", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 500 })));
    const { extractLineItems } = await load("");
    const r = await extractLineItems("BRK-200 | bracket | 2 | ea | 4.20 | 8.40");
    expect(r.provider).toBe("mock");
  });
});
