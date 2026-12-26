"""Asks an OpenAI-compatible model to sort the letters. Any failure falls back to the phrase rules, and says so."""
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from . import reader

CHUNK = 8
DEADLINE = 45.0
_busy = threading.BoundedSemaphore(2)


def connected() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def ask(text: str, deadline: float) -> tuple[str, str]:
    body = {"messages": [{"role": "user", "content": text}], "max_tokens": 1500, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"user-agent": "letter-pilot-gate"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=headers,
                   timeout=httpx.Timeout(left, connect=min(left, 5)))
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model behind the gateway")
    label = d.get("x_label") or d.get("model") or "language model"
    return d["choices"][0]["message"]["content"], str(label)[:60]


def read(sheet: dict, letters: list[dict], asker=ask) -> dict:
    """{answers, by, label, notice}: `by` is "model" only when the model answered for every batch."""
    why = "No model is connected here."
    if asker is not ask or connected():
        if not _busy.acquire(blocking=False):
            why = "The model is busy with other visitors."
        else:
            try:
                deadline = time.monotonic() + DEADLINE
                parts = [letters[i:i + CHUNK] for i in range(0, len(letters), CHUNK)]
                pool = ThreadPoolExecutor(4)
                try:
                    jobs = [pool.submit(asker, reader.prompt(sheet, p), deadline) for p in parts]
                    got = [j.result(timeout=max(0.1, deadline - time.monotonic())) for j in jobs]
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)
                raw = [a for text, _ in got for a in reader.parse_answers(text)]
                return {"answers": reader.check_answers(letters, raw), "by": "model", "label": got[0][1] if got else "",
                        "notice": ""}
            except Exception as e:  # any fault of the other side must end in an answer, not an error page
                why = "The model did not give a usable answer."
                logging.getLogger("uvicorn.error").warning("model call failed: %s", type(e).__name__)
            finally:
                _busy.release()
    return {"answers": reader.read_by_phrases(sheet, letters), "by": "rules", "label": "Phrase rules",
            "notice": f"{why} The phrase rules read the letters instead."}
