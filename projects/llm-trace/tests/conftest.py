import pytest

from llmtrace import llm
from llmtrace.tracing import EXPORTER


@pytest.fixture(autouse=True)
def hermetic(monkeypatch):
    monkeypatch.setattr(llm, "LLM_MODE", "offline")
    monkeypatch.setattr(llm, "OLLAMA_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(llm, "ANTHROPIC_API_KEY", None)
    monkeypatch.setattr(llm, "OPENAI_API_KEY", None)
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", None)
    EXPORTER.clear()
    yield
    EXPORTER.clear()
