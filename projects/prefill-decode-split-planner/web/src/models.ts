import { readConfig } from "./model";

/** The fields of the published config.json files that the planner reads. */
export const CONFIGS: Record<string, Record<string, unknown>> = {
  "Llama-3.3-70B": {
    architectures: ["LlamaForCausalLM"], hidden_size: 8192, intermediate_size: 28672, num_attention_heads: 64,
    num_key_value_heads: 8, num_hidden_layers: 80, vocab_size: 128256,
  },
  "Qwen3-235B-A22B": {
    architectures: ["Qwen3MoeForCausalLM"], hidden_size: 4096, intermediate_size: 12288, moe_intermediate_size: 1536,
    num_attention_heads: 64, num_key_value_heads: 4, head_dim: 128, num_hidden_layers: 94, num_experts: 128,
    num_experts_per_tok: 8, vocab_size: 151936,
  },
  "DeepSeek-V3": {
    architectures: ["DeepseekV3ForCausalLM"], hidden_size: 7168, intermediate_size: 18432, moe_intermediate_size: 2048,
    num_attention_heads: 128, num_key_value_heads: 128, num_hidden_layers: 61, first_k_dense_replace: 3,
    n_routed_experts: 256, n_shared_experts: 1, num_experts_per_tok: 8, kv_lora_rank: 512, q_lora_rank: 1536,
    qk_rope_head_dim: 64, qk_nope_head_dim: 128, v_head_dim: 128, vocab_size: 129280,
  },
};

export const preset = (name: string) => readConfig(JSON.stringify(CONFIGS[name]), name);
