import { describe, expect, it, vi } from "vitest";
import { sampleBook } from "./book";
import { CHANGES, CURRENT } from "./changes";
import { edgePeople } from "./edges";
import { execute, type Input } from "./execute";
import { judge } from "./gate";
import { writeRecord } from "./record";
import { problemsOf, suggest } from "./repair";
import { run, type WorkerLike } from "./run";

const book = sampleBook();
const hourly = CHANGES[0];
const input = (code: string): Input => ({ base: CURRENT, code, book, edges: edgePeople(book.plans), own: hourly.tests, kept: [] });
const replay = async (code: string) => judge(input(code), execute(input(code)), hourly.scope);
const fixed = hourly.code.replace("(40 * 52) / 12", "130");
const ask = { code: hourly.code, intent: hourly.says, problems: [] };

describe("suggesting a repair", () => {
  it("offers a model repair only after it passes the replay", async () => {
    const s = await suggest(CURRENT, ask, replay, async () => ({ source: "model", label: "m", code: fixed }));
    expect([s.fromModel, s.repair!.report.verdict]).toEqual([true, "ship"]);
  });
  it("refuses a model repair that still breaks a rule and falls back to undoing", async () => {
    const s = await suggest(CURRENT, ask, replay, async () => ({ source: "model", label: "m", code: hourly.code }));
    expect(s.fromModel).toBe(false);
    expect(s.note).toContain("refused");
    expect(s.repair!.report.newBreaks).toEqual([]);
  });
  it("still answers when there is no model", async () => {
    const s = await suggest(CURRENT, ask, replay, async () => ({ source: "rules", reason: "No model is connected." }));
    expect([s.fromModel, s.note]).toEqual([false, "No model is connected."]);
  });
  it("sends amounts but no ids to the server", async () => {
    const sent = problemsOf(await replay(hourly.code)).join("\n");
    expect(sent).toContain("$");
    for (const p of book.people) expect(sent).not.toContain(p.id);
  });
});

describe("running in a worker", () => {
  const fake = (behave: (w: WorkerLike) => void) => {
    const w: WorkerLike = { onmessage: null, onerror: null, terminate: vi.fn(), postMessage: () => behave(w) };
    queueMicrotask(() => w.onmessage?.({ data: { ready: true } } as MessageEvent));
    return w;
  };
  it("stops code that never ends, then runs the next version", async () => {
    const stuck = fake(() => {});
    expect(await run(input("x"), () => stuck, 20)).toMatchObject({ failure: expect.stringContaining("stopped") });
    expect(stuck.terminate).toHaveBeenCalled();
    const good = fake((w) => w.onmessage?.({ data: { done: execute(input(fixed)) } } as MessageEvent));
    expect(await run(input(fixed), () => good, 20)).toHaveProperty("next");
  });
});

describe("the decision record", () => {
  it("states the verdict, the breaks and the code it was made for", async () => {
    const text = writeRecord(hourly, hourly.code, hourly.scope, await replay(hourly.code), "abc");
    expect(text).toContain("# Sent back: ");
    expect(text).toContain("SHA-256: abc");
    expect(text).toContain("(40 * 52) / 12");
    expect(writeRecord(hourly, fixed, hourly.scope, await replay(fixed), "abc")).toContain("# Signed off: ");
  });
  it("shows it when the reviewer widened the scope", async () => {
    const text = writeRecord(hourly, fixed, { ...hourly.scope, payType: "any" }, await replay(fixed), "abc");
    expect(text).toContain("Declared scope: affordability for hourly");
    expect(text).toContain("Scope used by the reviewer: affordability for everyone");
  });
});
