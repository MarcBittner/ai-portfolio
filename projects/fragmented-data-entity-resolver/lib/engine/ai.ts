import { claudeConfigured, claudeJson, MODEL_LABEL, obj, list } from "../claude";
import { chat, extractJson, gatewayConfigured } from "../llm";
import type { Listing, Pair, Proposal, Spec } from "./types";

export const VERDICTS = ["merge", "no_merge", "unsure"];

export const anyModel = () => claudeConfigured() || gatewayConfigured();

export function validate(raw: unknown, pair: Pair, spec: Spec): { proposal: Proposal; note: string } | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const r = raw as Record<string, unknown>;
  if (typeof r.verdict !== "string" || !VERDICTS.includes(r.verdict)) return null;
  const cited = Array.isArray(r.fields) ? r.fields.filter((f): f is string => typeof f === "string" && spec.fields.includes(f)) : [];
  const reason = String(r.reason ?? "").slice(0, 160);
  const ok = spec.agreeing(pair);
  if (r.verdict === "merge" && (!cited.length || !cited.every((f) => ok.includes(f)))) {
    return {
      proposal: { verdict: "unsure", fields: cited, reason, tier: "", label: "" },
      note: "merge cited evidence that is not in the match card, downgraded to unsure",
    };
  }
  return { proposal: { verdict: r.verdict, fields: cited, reason, tier: "", label: "" }, note: "" };
}

const schema = (spec: Spec) => obj({
  verdict: { type: "string", enum: VERDICTS },
  fields: list({ type: "string", enum: [...spec.fields] }),
  reason: { type: "string" },
});

function offline(spec: Spec, pair: Pair, why: string): Proposal {
  const h = spec.heuristic(pair);
  h.label = `${why}: offline rule-based proposer`;
  return h;
}

export async function propose(pair: Pair, x: Listing, y: Listing, spec: Spec, visitor: string, ip = ""): Promise<Proposal> {
  if (!anyModel()) return spec.heuristic(pair);
  const question = spec.card(pair, x, y);
  const finish = (raw: unknown, tier: string, label: string): Proposal | null => {
    const v = validate(raw, pair, spec);
    if (!v) return null;
    return { ...v.proposal, tier, label: `${label}${v.note ? ` · ${v.note}` : ""}` };
  };
  const c = await claudeJson(spec.system, question, schema(spec), visitor, ip);
  const fromClaude = c && finish(c, "claude", MODEL_LABEL);
  if (fromClaude) return fromClaude;
  const res = await chat(spec.system, question, visitor, 120, 25000);
  if (!res) return offline(spec, pair, "model unavailable");
  const fromGateway = finish(extractJson(res.text), res.tier, `${res.tier}: ${res.label}`);
  return fromGateway ?? offline(spec, pair, "model reply was not valid JSON");
}
