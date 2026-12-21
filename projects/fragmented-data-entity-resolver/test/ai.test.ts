import { byDecision } from "../lib/engine/engine";
import { propose, VERDICTS } from "../lib/engine/ai";
import { REVIEW } from "../lib/engine/types";
import { worldFromSeed } from "../lib/seed";
import * as claude from "../lib/claude";
import * as llm from "../lib/llm";

jest.mock("../lib/claude", () => ({ ...jest.requireActual("../lib/claude"), claudeJson: jest.fn(), claudeConfigured: jest.fn() }));
jest.mock("../lib/llm", () => ({ ...jest.requireActual("../lib/llm"), chat: jest.fn(), gatewayConfigured: jest.fn() }));

const claudeJson = claude.claudeJson as jest.Mock, claudeOn = claude.claudeConfigured as jest.Mock;
const chat = llm.chat as jest.Mock, gatewayOn = llm.gatewayConfigured as jest.Mock;

const customer = worldFromSeed("customer");
const sports = worldFromSeed("sports");
const first = byDecision(customer, REVIEW)[0];
const ask = (w = customer, p = first) => propose(p, w.toks.get(p.a)!, w.toks.get(p.b)!, w.spec, "v1");

beforeEach(() => {
  jest.resetAllMocks();
  claudeOn.mockReturnValue(false);
  gatewayOn.mockReturnValue(false);
});

describe("Ask AI", () => {
  it("answers with the rule-based proposer when no model is configured", async () => {
    const p = await ask();
    expect(p.label).toBe("offline rule-based proposer");
    expect(claudeJson).not.toHaveBeenCalled();
  });

  it("shows Claude only the masked card and names Claude as the answerer", async () => {
    claudeOn.mockReturnValue(true);
    claudeJson.mockResolvedValue({ verdict: "no_merge", fields: [], reason: "names differ" });
    const p = await ask();
    expect(p).toMatchObject({ verdict: "no_merge", tier: "claude", label: "Claude Opus 5.5" });
    const [, prompt] = claudeJson.mock.calls[0];
    for (const r of [customer.raw.get(first.a), customer.raw.get(first.b)] as unknown as { email: string; dob: string; last: string }[]) {
      for (const v of [r.email, r.dob, r.last]) if (v) expect(prompt).not.toContain(v);
    }
  });

  it("downgrades a Claude merge that cites a field the card does not show", async () => {
    claudeOn.mockReturnValue(true);
    claudeJson.mockResolvedValue({ verdict: "merge", fields: ["email"], reason: "same" });
    const p = await ask();
    expect(p.verdict).toBe("unsure");
    expect(p.label).toContain("downgraded to unsure");
  });

  it("falls back to the gateway when Claude does not answer, and labels the tier", async () => {
    claudeOn.mockReturnValue(true);
    claudeJson.mockResolvedValue(null);
    gatewayOn.mockReturnValue(true);
    chat.mockResolvedValue({ text: '{"verdict":"merge","fields":["email"],"reason":"same"}', tier: "fallback", label: "Qwen2.5-3B" });
    const p = await ask();
    expect(p.verdict).toBe("unsure");
    expect(p.label).toContain("Qwen2.5-3B");
  });

  it("falls back to the rule-based proposer, and says so, when no model answers", async () => {
    claudeOn.mockReturnValue(true);
    claudeJson.mockResolvedValue(null);
    chat.mockResolvedValue(null);
    const p = await ask();
    expect(p.label).toContain("offline rule-based proposer");
    expect(p.label).toContain("model unavailable");
    expect(VERDICTS).toContain(p.verdict);
  });

  it("falls back when the gateway reply is not JSON", async () => {
    gatewayOn.mockReturnValue(true);
    chat.mockResolvedValue({ text: "I think so", tier: "hosted", label: "x" });
    expect((await ask()).label).toContain("not valid JSON");
  });

  it("gives transfers their own question and flags a merge with no home town as unsure", async () => {
    gatewayOn.mockReturnValue(true);
    chat.mockResolvedValue({ text: '{"verdict":"merge","fields":["home_town"],"reason":"same"}', tier: "hosted", label: "model" });
    const p = byDecision(sports, REVIEW).find((x) => x.feats.home_town === null)!;
    expect((await ask(sports, p)).verdict).toBe("unsure");
    const [system, prompt] = chat.mock.calls[0];
    expect(system).toContain("athlete");
    expect(prompt).toContain("home_town: missing");
  });
});
