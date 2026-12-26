"""Asks an OpenAI-compatible model for a rewrite. The page checks the reply before anyone sees it as usable."""
import os

import httpx

QUESTION = (
    "You write multiple-choice questions for a school course. Rewrite the question so that it tests the same objective. "
    "Use only what the lesson says. Give four answers of about equal length, one of them right, with no 'always', 'never', "
    "'only', 'all' or 'none'. The right answer must not repeat words of the question. Copy into 'passage' one sentence of the lesson, "
    "word for word, that teaches the right answer. Reply with JSON alone: "
    '{"stem": "...", "options": ["...", "...", "...", "..."], "answer": "B", "passage": "...", "why": "..."}'
)
PASSAGE = (
    "You write lessons for a school course. A question tests something the lesson does not teach. Write the missing passage: "
    "two to four short, true sentences, one of which teaches the right answer. No figures, no studies, no links, no heading. "
    "Reply with the passage alone."
)


class NoModel(Exception):
    """The reason is written for the person at the screen."""


async def ask(task: str, lesson: str, objective: str, question: str, visitor: str) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise NoModel("no model is connected")
    body = {
        "messages": [
            {"role": "system", "content": QUESTION if task == "question" else PASSAGE},
            {"role": "user", "content": f"Objective: {objective}\n\nQuestion:\n{question}\n\nLesson:\n{lesson}"},
        ],
        "max_tokens": 700,
    }
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"x-visitor-id": visitor, "user-agent": "lesson-draft-mastery-gate"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    url = base if base.endswith("/chat/completions") else f"{base.removesuffix('/v1')}/v1/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=float(os.environ.get("LLM_TIMEOUT", "40"))) as client:
            reply = await client.post(url, json=body, headers=headers)
        if reply.status_code != 200:
            raise NoModel("the model did not answer")
        data = reply.json()
        text = data["choices"][0]["message"]["content"]
        if data.get("x_tier") == "offline" or not isinstance(text, str) or not text.strip():
            raise NoModel("the model did not answer")
        return text.strip()[:8000], str(data.get("x_label") or data.get("model") or "language model")[:80]
    except httpx.TimeoutException as e:
        raise NoModel("the model took too long") from e
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise NoModel("the model did not answer") from e
