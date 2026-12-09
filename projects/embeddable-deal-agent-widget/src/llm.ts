import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import { generateText } from "ai";

export type Reply = { text: string; tier: string; label: string };
export type Chat = (system: string, prompt: string, maxTokens: number, visitor: string) => Promise<Reply>;

export function gatewayChat(baseUrl: string): Chat {
  const provider = createOpenAICompatible({ name: "gateway", baseURL: `${baseUrl.replace(/\/$/, "")}/v1` });
  return async (system, prompt, maxTokens, visitor) => {
    const r = await generateText({
      model: provider("auto"), system, prompt, maxOutputTokens: maxTokens, temperature: 0, maxRetries: 0,
      headers: { "x-visitor-id": visitor }, abortSignal: AbortSignal.timeout(maxTokens <= 60 ? 10_000 : 25_000),
      include: { responseBody: true },
    });
    const body = (r.response.body ?? {}) as { x_tier?: string; x_label?: string; model?: string };
    return { text: r.text, tier: body.x_tier ?? "model", label: body.x_label ?? body.model ?? "model" };
  };
}
