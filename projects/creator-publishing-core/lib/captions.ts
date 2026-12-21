export const PLATFORMS = ["instagram", "x", "linkedin", "pinterest"] as const;
export type Platform = (typeof PLATFORMS)[number];

export const PLATFORM_LIMITS: Record<Platform, number> = {
  instagram: 2200,
  x: 280,
  linkedin: 3000,
  pinterest: 500,
};

export function isPlatform(value: string): value is Platform {
  return (PLATFORMS as readonly string[]).includes(value);
}

export type Ask = (system: string, prompt: string) => Promise<{ text: string; model: string; tier: string }>;

export type CaptionDraft = {
  caption: string;
  platform: Platform;
  limit: number;
  source: string;
  modelTier: string | null;
  note: string;
};

function clamp(text: string, limit: number): string {
  if (text.length <= limit) return text;
  return `${text.slice(0, Math.max(0, limit - 1)).trimEnd()}…`;
}

export function rulesCaption(brief: string, platform: Platform): string {
  const clean = brief.replace(/\s+/g, " ").trim().replace(/[.!]+$/, "");
  const tag =
    platform === "x" ? "#buildinpublic" : platform === "linkedin" ? "#creatorbusiness" : "#creatorlife";
  const base = clean ? `${clean}. ${tag}` : `New from the studio. ${tag}`;
  return clamp(base, PLATFORM_LIMITS[platform]);
}

/** Returns why a caption is unusable on a channel, or null when it is fine. */
export function checkCaption(caption: string, platform: Platform): string | null {
  const text = caption.trim();
  if (!text) return "caption is empty";
  if (text.length > PLATFORM_LIMITS[platform]) {
    return `caption is ${text.length} characters; ${platform} allows ${PLATFORM_LIMITS[platform]}`;
  }
  if (/^\{.*\}$/s.test(text) || /^null$/i.test(text)) return "caption looks like raw JSON or null";
  return null;
}

export async function draftCaption(
  brief: string,
  platform: Platform,
  ask?: Ask,
): Promise<CaptionDraft> {
  const limit = PLATFORM_LIMITS[platform];
  if (!ask) {
    return {
      caption: rulesCaption(brief, platform),
      platform,
      limit,
      source: "rules template (gateway not configured)",
      modelTier: null,
      note: "LLM_GATEWAY_URL is not set; a deterministic template wrote this caption.",
    };
  }
  try {
    const reply = await ask(
      `Write one short social caption for ${platform} (under ${Math.min(limit, 200)} characters). No quotes, no markdown.`,
      brief.slice(0, 300),
    );
    const cleaned = reply.text.replace(/^["'\s]+|["'\s]+$/g, "").trim();
    if (!cleaned) throw new Error("model returned an empty caption");
    const caption = clamp(cleaned, limit);
    const problem = checkCaption(caption, platform);
    if (problem) throw new Error(problem);
    return {
      caption,
      platform,
      limit,
      source: `model ${reply.model} (${reply.tier} tier)`,
      modelTier: reply.tier,
      note: "Drafted by the shared model gateway; code checked length and shape for this channel.",
    };
  } catch (error) {
    const why = error instanceof Error ? error.message : "model unavailable";
    return {
      caption: rulesCaption(brief, platform),
      platform,
      limit,
      source: "rules template (model reply not used)",
      modelTier: null,
      note: `Model reply was not used (${why}); the deterministic template answered.`,
    };
  }
}
