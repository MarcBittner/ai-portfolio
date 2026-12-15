import { generateText } from "ai";
import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import type { Completer, Completion } from "./types.ts";
import { estimateTokens } from "./models.ts";

const SYSTEM = "You are a concise assistant inside an enterprise AI platform. Answer in at most three sentences.";

export function gatewayCompleter(id: string, baseUrl: string, maxTokensCap: number): Completer {
  const provider = createOpenAICompatible({ name: "gateway", baseURL: baseUrl.replace(/\/$/, "") + "/v1" });
  const shaped = id === "small-fast" ? 50 : id === "mid-balanced" ? 120 : 160;
  return {
    id,
    async complete(prompt, opts) {
      const res = await generateText({
        model: provider.chatModel("auto"),
        system: SYSTEM,
        prompt,
        maxTokens: Math.min(opts.maxTokens, shaped, maxTokensCap),
        maxRetries: 0,
        abortSignal: AbortSignal.timeout(20000),
        headers: { "x-visitor-id": opts.visitor },
      });
      const out: Completion = {
        text: res.text,
        inTokens: res.usage.promptTokens || estimateTokens(prompt),
        outTokens: res.usage.completionTokens || estimateTokens(res.text),
      };
      const tier = (res.response.body as { x_tier?: string } | undefined)?.x_tier;
      if (tier) out.tier = tier;
      return out;
    },
  };
}

export async function bedrockCompleter(maxTokensCap: number): Promise<Completer | null> {
  const region = process.env.AWS_REGION;
  const accessKeyId = process.env.AWS_ACCESS_KEY_ID;
  const secretAccessKey = process.env.AWS_SECRET_ACCESS_KEY;
  if (process.env.PROVIDER !== "bedrock" || !region || !accessKeyId || !secretAccessKey) return null;
  const { createAmazonBedrock } = await import("@ai-sdk/amazon-bedrock");
  const bedrock = createAmazonBedrock({ region, accessKeyId, secretAccessKey });
  const modelId = process.env.BEDROCK_MODEL_ID ?? "anthropic.claude-3-haiku-20240307-v1:0";
  return {
    id: "bedrock-claude",
    async complete(prompt, opts) {
      const res = await generateText({
        model: bedrock(modelId),
        system: SYSTEM,
        prompt,
        maxTokens: Math.min(opts.maxTokens, maxTokensCap),
        maxRetries: 0,
      });
      return { text: res.text, inTokens: res.usage.promptTokens, outTokens: res.usage.completionTokens, tier: "bedrock" };
    },
  };
}

export function offlineCompleter(): Completer {
  return {
    id: "offline-template",
    async complete(prompt) {
      const text = `[offline template] No model was reachable. Request received (${prompt.length} characters).`;
      return { text, inTokens: estimateTokens(prompt), outTokens: estimateTokens(text), tier: "offline" };
    },
  };
}
