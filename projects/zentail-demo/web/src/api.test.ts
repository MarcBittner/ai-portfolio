import { afterEach, describe, expect, it, vi } from "vitest";
import { get } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("session cookie race", () => {
  it("holds concurrent first-load requests until the first one has returned", async () => {
    const started: string[] = [];
    let release: () => void = () => undefined;
    const gate = new Promise<void>((r) => (release = r));
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        started.push(url);
        if (url === "/api/queue") await gate;
        return new Response("{}", { status: 200 });
      }),
    );
    const all = Promise.all([get("/api/queue"), get("/api/about"), get("/api/products")]);
    await new Promise((r) => setTimeout(r, 20));
    expect(started).toEqual(["/api/queue"]);
    release();
    await all;
    expect(started.sort()).toEqual(["/api/about", "/api/products", "/api/queue"]);
  });
});
