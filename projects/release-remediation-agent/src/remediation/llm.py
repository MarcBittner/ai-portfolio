"""The drafting model as a LangChain chat model. Default: a rule-based extractive drafter that needs no key.
Set MODEL_BASE_URL, MODEL_NAME and MODEL_API_KEY to use any OpenAI-compatible endpoint (a gateway, vLLM, a hosted provider)."""
from __future__ import annotations

import json
import os
import urllib.request

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


def sections(context: list[dict]) -> str:
    """Quote the remediation and verification sentences of the best-ranked document, each with its chunk id."""
    if not context:
        return ""
    top = context[0]["doc"]
    lines = []
    for hit in sorted((h for h in context if h["doc"] == top), key=lambda h: h["chunk"]):
        body = hit["text"].split(". ", 1)[1].replace("\n", " ")
        for heading in ("## Requirement", "## Remediation", "## Verification"):
            body = body.replace(heading, "")
        lines += [f"{s.strip().rstrip('.')}. [{hit['chunk']}]" for s in body.split(". ") if s.strip()]
    return "\n".join(lines)


class ExtractiveDrafter(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "extractive-drafter"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        context = json.loads(messages[-1].content)["context"]
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=sections(context)))])


class CompatibleChat(BaseChatModel):
    base_url: str
    model: str
    api_key: str = ""

    @property
    def _llm_type(self) -> str:
        return "openai-compatible"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        roles = {"system": "system", "human": "user", "ai": "assistant"}
        body = {"model": self.model, "temperature": 0, "messages": [{"role": roles[m.type], "content": m.content} for m in messages]}
        req = urllib.request.Request(self.base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json", "authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=45) as r:  # noqa: S310
            text = json.loads(r.read())["choices"][0]["message"]["content"]
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])


def drafter() -> BaseChatModel:
    if os.environ.get("MODEL_BASE_URL"):
        return CompatibleChat(base_url=os.environ["MODEL_BASE_URL"], model=os.environ.get("MODEL_NAME", "default"), api_key=os.environ.get("MODEL_API_KEY", ""))
    return ExtractiveDrafter()
