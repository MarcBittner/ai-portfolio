"""LiteLLM Router with fallbacks, response cache, spend per vendor and a budget.

The three providers are stand-ins registered as a LiteLLM custom provider, so routing, fallback and pricing run for
real without cloud credentials. The reply text is supplied by the caller's rule-based reader."""
import hashlib
import json
import os

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import litellm

PROVIDERS = {
    "bedrock": ("Amazon Bedrock", "anthropic.claude-haiku-4-5-20251001-v1:0"),
    "openai": ("OpenAI", "gpt-4o-mini"),
    "vertex": ("Google Vertex AI", "gemini-2.5-flash"),
}


class BudgetExceeded(Exception):
    pass


class AllProvidersFailed(Exception):
    pass


class _Simulated(litellm.CustomLLM):
    def completion(self, *args, **kwargs):
        provider = kwargs["model"].split("/")[-1]
        meta = kwargs["litellm_params"]["metadata"]
        if provider in meta["throttled"]:
            meta["attempts"].append({"provider": provider, "result": "429 throttled"})
            raise litellm.RateLimitError("throttled", llm_provider="sim", model=provider)
        meta["attempts"].append({"provider": provider, "result": "ok"})
        out = kwargs["model_response"]
        out.choices[0].message.content = meta["reply"]
        return out


litellm.custom_provider_map = [{"provider": "sim", "custom_handler": _Simulated()}]
litellm.suppress_debug_info = True
litellm.disable_end_user_cost_tracking = True

router = litellm.Router(
    model_list=[{"model_name": k, "litellm_params": {"model": f"sim/{k}"}} for k in PROVIDERS],
    fallbacks=[{"bedrock": ["openai", "vertex"]}],
    num_retries=0,
    disable_cooldowns=True,
)


class Gateway:
    def __init__(self):
        self.cache: dict[str, dict] = {}
        self.spend = 0.0
        self.calls = 0
        self.hits = 0

    def complete(self, prompt: str, reply: str, throttled: list[str], budget: float) -> dict:
        key = hashlib.sha256(prompt.encode()).hexdigest()
        if key in self.cache:
            self.hits += 1
            return {**self.cache[key], "cost": 0.0, "cached": True, "attempts": []}
        messages = [{"role": "user", "content": prompt}]
        tokens_in = litellm.token_counter(model="gpt-4o-mini", messages=messages)
        tokens_out = litellm.token_counter(model="gpt-4o-mini", text=reply)
        worst = max(self.price(p, tokens_in, tokens_out) for p in PROVIDERS)
        if self.spend + worst > budget:
            raise BudgetExceeded(f"spend ${self.spend:.5f} plus this call would pass the ${budget:g} budget")
        meta = {"throttled": throttled, "reply": reply, "attempts": []}
        try:
            out = router.completion(model="bedrock", messages=messages, metadata=meta)
        except litellm.RateLimitError as e:
            raise AllProvidersFailed("every provider is throttled") from e
        used = meta["attempts"][-1]["provider"]
        cost = self.price(used, tokens_in, tokens_out)
        self.spend += cost
        self.calls += 1
        result = {"text": out.choices[0].message.content, "provider": PROVIDERS[used][0], "model": PROVIDERS[used][1],
                  "tokens_in": tokens_in, "tokens_out": tokens_out}
        self.cache[key] = result
        return {**result, "cost": cost, "cached": False, "attempts": meta["attempts"]}

    @staticmethod
    def price(provider: str, tokens_in: int, tokens_out: int) -> float:
        entry = litellm.model_cost[PROVIDERS[provider][1]]
        return tokens_in * entry["input_cost_per_token"] + tokens_out * entry["output_cost_per_token"]


def real_model_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def real_model(system: str, prompt: str, visitor: str) -> str:
    out = litellm.completion(
        model="openai/free", api_base=real_model_url() + "/v1", api_key="unused", timeout=60, max_tokens=250,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        extra_headers={"x-visitor-id": visitor}, num_retries=0)
    return out.choices[0].message.content or json.dumps({})
