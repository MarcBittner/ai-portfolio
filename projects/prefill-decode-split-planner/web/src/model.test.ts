import { expect, test } from "vitest";
import { activeParams, BadConfig, expertsHit, kvBytesPerToken, readConfig, totalParams } from "./model";
import { CONFIGS, preset } from "./models";

test("parameter counts match the published sizes", () => {
  expect(totalParams(preset("Llama-3.3-70B")) / 1e9).toBeCloseTo(70.6, 0);
  expect(totalParams(preset("Qwen3-235B-A22B")) / 1e9).toBeCloseTo(235, 0);
  expect(activeParams(preset("Qwen3-235B-A22B")) / 1e9).toBeCloseTo(22, 0);
  expect(totalParams(preset("DeepSeek-V3")) / 1e9).toBeCloseTo(671, 0);
});

test("KV cache per token, by hand", () => {
  // 80 layers, 8 KV heads of 128, key and value, 2 bytes: 80 * 8 * 128 * 2 * 2
  expect(kvBytesPerToken(preset("Llama-3.3-70B"))).toBe(327_680);
  // MLA keeps one latent of 512 and a rope key of 64: 61 * 576 * 2
  expect(kvBytesPerToken(preset("DeepSeek-V3"))).toBe(70_272);
  expect(preset("DeepSeek-V3").attention).toBe("MLA");
  expect(preset("Llama-3.3-70B").attention).toBe("GQA");
});

test("one token wakes few experts, a prompt wakes nearly all", () => {
  const m = preset("DeepSeek-V3");
  expect(expertsHit(m, 1)).toBeCloseTo(8);
  expect(expertsHit(m, 32)).toBeCloseTo(256 * (1 - (248 / 256) ** 32));
  expect(expertsHit(m, 2048)).toBeCloseTo(256);
});

test("reads a nested config, and one without grouped heads", () => {
  expect(readConfig(JSON.stringify({ text_config: CONFIGS["Llama-3.3-70B"] })).layers).toBe(80);
  const { num_key_value_heads: _, ...old } = CONFIGS["Llama-3.3-70B"];
  expect(readConfig(JSON.stringify(old)).attention).toBe("MHA");
});

test.each([
  ["", "not valid JSON"],
  ["[]", "one JSON object"],
  ["{}", "num_hidden_layers"],
  [JSON.stringify({ ...CONFIGS["Llama-3.3-70B"], hidden_size: "8192" }), "hidden_size"],
  [JSON.stringify({ ...CONFIGS["Llama-3.3-70B"], num_hidden_layers: -1 }), "num_hidden_layers"],
  [JSON.stringify({ ...CONFIGS["Llama-3.3-70B"], num_key_value_heads: 128 }), "larger than"],
  [JSON.stringify({ ...CONFIGS["Llama-3.3-70B"], num_hidden_layers: 1e12 }), "far outside"],
])("a bad config says what is wrong: %s", (text, says) => {
  expect(() => readConfig(text)).toThrow(BadConfig);
  expect(() => readConfig(text)).toThrow(says);
});

test("a zero or a null in a config means there is none", () => {
  const all = readConfig(JSON.stringify({ ...CONFIGS["DeepSeek-V3"], first_k_dense_replace: 0, n_shared_experts: 0 }));
  expect(all.sparseLayers).toBe(61);
  expect(readConfig(JSON.stringify({ ...CONFIGS["DeepSeek-V3"], q_lora_rank: null })).attention).toBe("MLA");
});

test("a model with mixed attention is refused, not misjudged", () => {
  const mixed = { ...CONFIGS["Llama-3.3-70B"], layer_types: ["full_attention", "linear_attention"] };
  expect(() => readConfig(JSON.stringify(mixed))).toThrow("linear_attention");
  expect(() => readConfig(JSON.stringify({ ...CONFIGS["Llama-3.3-70B"], attn_type_list: [1, 0] }))).toThrow("attention");
  expect(readConfig(JSON.stringify({ ...CONFIGS["Llama-3.3-70B"], layer_types: ["full_attention"], attn_type_list: [1] })).layers).toBe(80);
});
