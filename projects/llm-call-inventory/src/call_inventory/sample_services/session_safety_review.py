import os

import anthropic

MODEL = "claude-sonnet-4-5"

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def flag_adverse_events(participant_transcript: str, protocol: str):
    return client.messages.create(
        model=MODEL,
        max_tokens=1024,
        tools=[{"name": "report_flag", "input_schema": {"type": "object"}}],
        messages=[{"role": "user", "content": f"{protocol}\n\n{participant_transcript}"}],
    )
