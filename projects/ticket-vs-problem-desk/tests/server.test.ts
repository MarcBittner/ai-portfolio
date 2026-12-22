import type { AddressInfo } from "node:net";
import { fileURLToPath } from "node:url";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { app } from "../src/server.js";
import { byKeywords, sortNote, type Chat } from "../src/sorter.js";

const NOTE = "The shelf count said four and the shelf was empty at packing";
const reply = (text: string): Chat => async () => ({ text, label: "test model" });

describe("note sorting", () => {
  it("accepts a model answer that quotes the note", async () => {
    const r = await sortNote(NOTE, "v", reply('{"problem":"late-backorders","evidence":"shelf was empty"}'));
    expect(r).toMatchObject({ problem: "late-backorders", source: "test model" });
  });

  it("rejects an invented quote and says so", async () => {
    const r = await sortNote(NOTE, "v", reply('{"problem":"status-calls","evidence":"customers call all day"}'));
    expect(r.source).toBe("Keyword rules (no model)");
    expect(r.checked).toBe("Model quoted words that are not in the note");
    expect(r.problem).toBe("late-backorders");
  });

  it("falls back when the model is down and admits when nothing matches", async () => {
    const down: Chat = async () => { throw new Error("down"); };
    expect((await sortNote(NOTE, "v", down)).checked).toBe("Model unavailable");
    expect(byKeywords("the coffee machine is broken").problem).toBeNull();
  });
});

describe("server", () => {
  const server = app({ webDir: fileURLToPath(new URL("../web", import.meta.url)) });
  let base = "";
  beforeAll(async () => {
    await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });
  afterAll(() => { server.close(); });

  it("answers health and sorts a note", async () => {
    expect((await fetch(`${base}/health`)).status).toBe(200);
    const res = await fetch(`${base}/api/sort`, { method: "POST", body: JSON.stringify({ note: NOTE }) });
    expect((await res.json()).problem).toBe("late-backorders");
  });

  it("refuses an empty note and paths outside the web folder", async () => {
    expect((await fetch(`${base}/api/sort`, { method: "POST", body: '{"note":" "}' })).status).toBe(400);
    expect((await fetch(`${base}/..%2fpackage.json`)).status).toBe(404);
  });
});
