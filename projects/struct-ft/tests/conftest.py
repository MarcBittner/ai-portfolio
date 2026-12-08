import os

import pytest

os.environ.update({"LLM_MODE": "offline", "OLLAMA_BASE_URL": "http://127.0.0.1:9"})
for _key in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY",
             "STRUCTFT_TUNED_MODEL"):
    os.environ.pop(_key, None)


@pytest.fixture(scope="session")
def eval_docs():
    from structft import finetune

    return finetune.load_eval_docs()


def fake_secret(prefix: str = "sk-", n: int = 32) -> str:
    return prefix + "a1B2" * (n // 4)
