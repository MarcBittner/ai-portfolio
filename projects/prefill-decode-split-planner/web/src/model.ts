/** What a model costs to run, read from its config.json. Counts only; no hardware here. */

export interface Model {
  name: string;
  layers: number;
  hidden: number;
  /** Values the attention scores are computed over, per layer: heads x key size, heads x value size. */
  keyWidth: number;
  valueWidth: number;
  /** Numbers kept per token and layer in the KV cache. */
  kvPerLayer: number;
  attention: "MHA" | "GQA" | "MQA" | "MLA";
  /** Weights read in each step whatever the batch holds. */
  fixedParams: number;
  /** One set of experts per sparse layer. */
  sparseLayers: number;
  experts: number;
  expertsPerToken: number;
  expertParams: number;
}

export class BadConfig extends Error {}

type Raw = Record<string, unknown>;

function need(raw: Raw, key: string): number {
  const v = raw[key];
  if (typeof v !== "number" || !Number.isFinite(v) || v <= 0) {
    throw new BadConfig(`config.json has no usable "${key}".`);
  }
  if (v > 1e7) throw new BadConfig(`"${key}" is ${v}, which is far outside any known model.`);
  return v;
}

function maybe(raw: Raw, ...keys: string[]): number {
  for (const key of keys) if (typeof raw[key] === "number") return raw[key] === 0 ? 0 : need(raw, key);
  return 0;
}

export function readConfig(text: string, name = "your model"): Model {
  let raw: Raw;
  try {
    raw = JSON.parse(text) as Raw;
  } catch {
    throw new BadConfig("This is not valid JSON. Paste the whole config.json of the model.");
  }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new BadConfig("config.json must be one JSON object.");
  if (raw.text_config && typeof raw.text_config === "object") raw = raw.text_config as Raw;

  const kinds = Array.isArray(raw.layer_types) ? raw.layer_types : [];
  const other = kinds.find((k) => k !== "full_attention") ?? (Array.isArray(raw.attn_type_list) && raw.attn_type_list.includes(0) ? "linear" : undefined);
  if (other) throw new BadConfig(`Some layers of this model use "${String(other).slice(0, 40)}" attention. The planner only knows full attention in each layer.`);

  const layers = need(raw, "num_hidden_layers");
  const hidden = need(raw, "hidden_size");
  const heads = need(raw, "num_attention_heads");
  const kvHeads = maybe(raw, "num_key_value_heads") || heads;
  if (kvHeads > heads) throw new BadConfig("num_key_value_heads is larger than num_attention_heads.");
  const headDim = maybe(raw, "head_dim") || hidden / heads;
  const dense = need(raw, "intermediate_size");
  const vocab = need(raw, "vocab_size");
  const kvRank = maybe(raw, "kv_lora_rank");

  let attentionParams: number, keyWidth: number, valueWidth: number, kvPerLayer: number;
  let attention: Model["attention"];
  if (kvRank) {
    const qRank = maybe(raw, "q_lora_rank");
    const rope = need(raw, "qk_rope_head_dim");
    const nope = need(raw, "qk_nope_head_dim");
    const value = need(raw, "v_head_dim");
    attention = "MLA";
    keyWidth = heads * (rope + nope);
    valueWidth = heads * value;
    kvPerLayer = kvRank + rope;
    attentionParams = (qRank ? hidden * qRank + qRank * keyWidth : hidden * keyWidth) + hidden * (kvRank + rope) + kvRank * heads * (nope + value) + valueWidth * hidden;
  } else {
    attention = kvHeads === heads ? "MHA" : kvHeads === 1 ? "MQA" : "GQA";
    keyWidth = valueWidth = heads * headDim;
    kvPerLayer = 2 * kvHeads * headDim;
    attentionParams = 2 * hidden * keyWidth + 2 * hidden * kvHeads * headDim;
  }

  const experts = maybe(raw, "n_routed_experts", "num_experts", "num_local_experts");
  const expertsPerToken = experts ? need(raw, "num_experts_per_tok") : 0;
  if (expertsPerToken > experts) throw new BadConfig("num_experts_per_tok is larger than the number of experts.");
  const expertWidth = experts ? maybe(raw, "moe_intermediate_size") || dense : 0;
  const denseLayers = experts ? Math.min(layers, maybe(raw, "first_k_dense_replace")) : layers;
  const sparseLayers = layers - denseLayers;
  const shared = 3 * hidden * expertWidth * maybe(raw, "n_shared_experts");
  const tied = raw.tie_word_embeddings === true;
  return {
    name, layers, hidden, keyWidth, valueWidth, kvPerLayer, attention, sparseLayers, experts, expertsPerToken,
    expertParams: 3 * hidden * expertWidth,
    fixedParams: layers * attentionParams + denseLayers * 3 * hidden * dense + sparseLayers * shared + (tied ? 1 : 2) * vocab * hidden,
  };
}

export const totalParams = (m: Model) => m.fixedParams + m.sparseLayers * m.experts * m.expertParams;

/** Parameters one token passes through. */
export const activeParams = (m: Model) => m.fixedParams + m.sparseLayers * m.expertsPerToken * m.expertParams;

/** The KV cache is kept in 16 bit. */
export const kvBytesPerToken = (m: Model) => 2 * m.layers * m.kvPerLayer;

/** Experts that at least one of n tokens is sent to, per layer, if tokens pick evenly. */
export const expertsHit = (m: Model, tokens: number) =>
  m.experts ? m.experts * (1 - (1 - m.expertsPerToken / m.experts) ** tokens) : 0;
