import { createBatcher, parseSSE, streamSSE, StreamError } from "./sse";
import { json, sseBody } from "../test-utils";

describe("parseSSE", () => {
  it("returns whole events and keeps the partial tail", () => {
    const a = parseSSE('event: token\ndata: {"t":"Hi "}\n\nevent: tok');
    expect(a.events).toEqual([{ event: "token", data: { t: "Hi " } }]);
    const b = parseSSE(a.rest + 'en\ndata: {"t":"there"}\n\n');
    expect(b.events).toEqual([{ event: "token", data: { t: "there" } }]);
    expect(b.rest).toBe("");
  });

  it("defaults the event name and ignores blocks without data", () => {
    expect(parseSSE('data: {"a":1}\n\n: comment\n\n').events).toEqual([{ event: "message", data: { a: 1 } }]);
  });
});

describe("streamSSE", () => {
  it("delivers events split across arbitrary chunk boundaries", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => sseBody([["token", { t: "a" }], ["token", { t: "b" }], ["done", { n: 2 }]], 5)));
    const seen: string[] = [];
    await streamSSE("/x", {}, new AbortController().signal, (e) => seen.push(e.event + JSON.stringify(e.data)));
    expect(seen).toEqual(['token{"t":"a"}', 'token{"t":"b"}', 'done{"n":2}']);
  });

  it("turns an error response into a StreamError with the server's reason", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ detail: "This call has been scored." }, 409)));
    await expect(streamSSE("/x", {}, new AbortController().signal, () => {})).rejects.toMatchObject({ message: "This call has been scored.", status: 409 });
    await expect(streamSSE("/x", {}, new AbortController().signal, () => {})).rejects.toBeInstanceOf(StreamError);
  });
});

describe("createBatcher", () => {
  it("coalesces many tokens into one flush per frame", async () => {
    const flushed: string[] = [];
    const b = createBatcher((t) => flushed.push(t));
    for (const w of ["a", "b", "c", "d"]) b.push(w);
    expect(flushed).toEqual([]);
    await new Promise((r) => setTimeout(r, 60));
    expect(flushed).toEqual(["abcd"]);
    b.push("e");
    b.flushNow();
    expect(flushed).toEqual(["abcd", "e"]);
  });
});
