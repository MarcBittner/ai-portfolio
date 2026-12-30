"""The same loop on Claude, with the Anthropic SDK: streaming, tool use, prompt caching.

    pip install -e '.[claude]' && ANTHROPIC_API_KEY=... python -m handoffnote.claude
"""

import os

from . import evals, loop

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-6")


def claude(client, model: str = MODEL):
    def call(system, messages, tools):
        cached = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        with client.messages.stream(model=model, max_tokens=2000, system=cached, tools=tools, messages=messages) as stream:
            message = stream.get_final_message()
        return {"role": "assistant", "content": [block.model_dump(exclude_none=True) for block in message.content], "stop_reason": message.stop_reason}

    return call


def main() -> int:
    from anthropic import Anthropic

    model = claude(Anthropic())
    report = evals.score(lambda transcript: loop.run(transcript, model)["facts"])
    print(f"{MODEL}: {report['right']} of {report['total']} figures right")
    for miss in report["misses"]:
        print("  ", miss)
    return 0 if not report["misses"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
