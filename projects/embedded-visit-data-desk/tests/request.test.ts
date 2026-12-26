import { afterEach, describe, expect, it, vi } from "vitest";
import { checkModelAsks, readByRules, readRequest, scrub } from "@/lib/request";
import { SAMPLES } from "@/lib/sample";

const short = (t: string) => readByRules(t).map((a) => `${a.field}/${a.use}`);
afterEach(() => { vi.unstubAllGlobals(); delete process.env.LLM_GATEWAY_URL; });

describe("reading a request by word rules", () => {
  it("finds the seven wishes in the sleep app's message", () => {
    expect(short(SAMPLES.sleep.message)).toEqual(["diagnosis/show", "medication/show", "next_visit/show", "medication/decide", "tracker.goal/decide", "visit_status/notify", "score/market"]);
  });
  it("keeps a wish without a purpose as not said", () => {
    expect(short("Please send us the diagnosis.")).toEqual(["diagnosis/unknown"]);
  });
  it("leaves out what the client says they do not need", () => {
    expect(short("Show the next appointment on the home screen. We do not need the dose.")).toEqual(["next_visit/show"]);
  });
  it("returns nothing for a text without a wish", () => {
    expect(short("Hello, how are you?")).toEqual([]);
  });
  it("quotes the client's own words", () => {
    for (const s of Object.values(SAMPLES)) for (const a of readByRules(s.message)) expect(s.message).toContain(a.quote);
  });
});

describe("checking the model", () => {
  const text = "Show the diagnosis on the home screen.";
  const good = { field: "diagnosis", use: "show", quote: "Show the diagnosis on the home screen" };
  it("drops unknown fields, unknown purposes and words the client never wrote", () => {
    const r = checkModelAsks(text, JSON.stringify({ asks: [good, good, { ...good, field: "ssn" }, { ...good, use: "sell" }, { ...good, field: "medication", quote: "send all medication" }] }));
    expect(r).toEqual({ asks: [{ ...good }], dropped: 3 });
  });
  it("refuses anything that is not the agreed form", () => {
    for (const bad of ["", "no json", "[]", "null", '{"asks":5}', '{"asks":[null]}']) expect(checkModelAsks(text, bad).asks).toEqual([]);
  });
  it("uses the model when it answers and the rules when it does not", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.test";
    const reply = (content: string) => vi.stubGlobal("fetch", async () => Response.json({ choices: [{ message: { content } }] }));
    reply("```json\n" + JSON.stringify({ asks: [good] }) + "\n```");
    expect((await readRequest(text, "v")).by).toBe("model");
    reply("sorry");
    expect(await readRequest(text, "v")).toMatchObject({ by: "rules", asks: [{ field: "diagnosis", use: "show" }] });
    vi.stubGlobal("fetch", async () => { throw new Error("gone"); });
    expect((await readRequest(text, "v")).by).toBe("rules");
  });
  it("does not hand the desk's cookie to the gateway", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.test";
    const seen: string[] = [];
    vi.stubGlobal("fetch", async (_: string, init: RequestInit) => (seen.push(JSON.stringify(init)), Response.json({})));
    await readRequest(text, "11111111-2222-3333-4444-555555555555");
    expect(seen).toHaveLength(1);
    expect(seen[0]).not.toContain("11111111-2222");
  });
  it("names what the word rules saw and the model left out", async () => {
    process.env.LLM_GATEWAY_URL = "http://gateway.test";
    vi.stubGlobal("fetch", async () => Response.json({ choices: [{ message: { content: JSON.stringify({ asks: [good] }) } }] }));
    expect((await readRequest(text + " Show the dose too.", "v")).note).toMatch(/dose/i);
  });
  it("masks addresses, dates and long numbers before the text leaves", () => {
    expect(scrub("Ask jo@clinic.test or +1 (555) 010-7788, born 1979-02-11 or 2/11/79, MRN 00482913")).toBe("Ask [email] or [number], born [date] or [date], MRN [number]");
  });
});
