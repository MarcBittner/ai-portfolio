from platform_llm import gateway_client

client = gateway_client(service="annotation-assist")


def suggest_labels(dialogue_sample: str, taxonomy: str):
    return client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=512,
        system=[{"type": "text", "text": taxonomy, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": dialogue_sample}],
    )
