import { claudeJson } from "../lib/claude";

const mockCreate = jest.fn();
jest.mock("@anthropic-ai/sdk", () => {
  const Anthropic = Object.assign(jest.fn(() => ({ messages: { create: mockCreate } })), { APIError: class extends Error {} });
  return { __esModule: true, default: Anthropic };
});

beforeEach(() => {
  process.env.ANTHROPIC_API_KEY = "test";
  mockCreate.mockReset();
  mockCreate.mockResolvedValue({ stop_reason: "end_turn", content: [{ type: "text", text: '{"verdict":"merge"}' }] });
});

describe("Ask AI limits", () => {
  it("stops one client address that keeps renewing its visitor id", async () => {
    let answered = 0;
    for (let i = 0; i < 45; i++) if (await claudeJson("s", "p", {}, `new-visitor-${i}`, "9.9.9.9")) answered++;
    expect(answered).toBe(40);
    expect(await claudeJson("s", "p", {}, "someone-else", "8.8.8.8")).toEqual({ verdict: "merge" });
  });

  it("stops one visitor behind many addresses", async () => {
    let answered = 0;
    for (let i = 0; i < 45; i++) if (await claudeJson("s", "p", {}, "same-visitor", `7.7.7.${i}`)) answered++;
    expect(answered).toBe(40);
  });
});
