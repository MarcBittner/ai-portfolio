import { allowedNumbers, BRAND, channel, isHook, normNum, type ChannelId, type HookType } from "./brand.ts";

export interface Variant {
  id: string;
  channel: ChannelId;
  hook: HookType;
  text: string;
  asset: string;
  writer: "model" | "planner";
  note?: string;
}

export interface Check {
  ok: boolean;
  problems: string[];
}

export function checkVariant(v: { channel: ChannelId; hook: unknown; text: unknown; asset: unknown }): Check {
  const problems: string[] = [];
  const c = channel(v.channel);
  if (!isHook(v.hook)) problems.push(`unknown hook type "${String(v.hook)}"`);
  if (typeof v.text !== "string" || !v.text.trim()) {
    problems.push("empty text");
    return { ok: false, problems };
  }
  const text = v.text.trim();
  if (text.length > c.limit) problems.push(`${text.length} characters, limit ${c.limit} for ${c.name}`);
  const lower = text.toLowerCase();
  for (const b of BRAND.banned) if (lower.includes(b)) problems.push(`banned claim "${b}"`);
  if (text.includes("!")) problems.push("exclamation mark breaks the brand voice");
  const allowed = allowedNumbers();
  for (const m of text.match(/\d[\d,.]*/g) ?? []) {
    if (!allowed.has(normNum(m))) problems.push(`number "${m}" is not in the brand facts`);
  }
  if (!BRAND.assets.some((a) => a.id === v.asset)) problems.push(`unknown asset "${String(v.asset)}"`);
  return { ok: problems.length === 0, problems };
}

export function citesProof(text: string): boolean {
  const t = text.toLowerCase();
  return /4\.7|2,?300|review|stars|“|"/.test(t);
}
