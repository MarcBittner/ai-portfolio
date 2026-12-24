"""Asks a language model for the next round of the change. The browser runs what comes back before anyone sees it."""
import os
import re

import httpx

EDITABLE = (
    "app/products/[sku]/page.tsx",
    "app/api/price-changed/route.ts",
    "schema.graphql",
    "backend/ContractPriceResolver.php",
)
MAX_CHARS = 12_000

SYSTEM = """You are a coding agent working on a shop: a Next.js 15 page, a GraphQL schema and a PHP 8.3 resolver on SQLite.
A reviewer sends your change back with numbered points. Fix every point and change nothing else.
What the project gives you:
- '@/lib/gql': gql(query, variables, {accountId}) returns the data and throws on any GraphQL error.
- '@/lib/session': getViewer() returns {accountId, name} or null. It must not be called inside unstable_cache.
- '@/lib/clock': now() returns the current Date. Use it instead of new Date().
- 'next/cache': unstable_cache and revalidateTag as in Next.js 15.
- The PHP class gets $context['accountId'] (string or null) and $context['now'] (UTC, like 2026-04-10T17:00:00Z).
- Tables: products(sku, list_cents, sale_cents),
  contract_prices(account_id, sku, min_quantity, unit_cents, valid_from, valid_to) with dates like 2026-04-10.
Other imports do not exist. Keep the data-price attribute and the class name.
Answer only with the complete new text of each file you change, each one starting with a line of this form:
=== path/of/the/file ==="""


class Refused(Exception):
    """The model's reply cannot be used. The message is shown to the reader."""


class NoAnswer(Exception):
    """The gateway is down, too slow, or has no model to offer."""


def read_reply(text: str, files: dict[str, str]) -> dict[str, str]:
    parts = re.split(r"^=== *(\S.*?) *===[ \t]*$", text, flags=re.MULTILINE)
    changed: dict[str, str] = {}
    for path, body in zip(parts[1::2], parts[2::2], strict=True):
        if path not in EDITABLE:
            raise Refused(f"The model tried to change {path[:80]}, which is not its to change.")
        body = re.sub(r"\A```[\w-]*\n|\n```\Z", "", body.strip()).strip() + "\n"
        if len(body) > MAX_CHARS:
            raise Refused(f"The model's {path} is too long.")
        if body != files.get(path):
            changed[path] = body
    if not changed:
        raise Refused("The model's reply changed no file.")
    return changed


async def ask_model(files: dict[str, str], brief: str, client: httpx.AsyncClient) -> tuple[str, str]:
    shown = "\n\n".join(f"=== {path} ===\n{files[path]}" for path in EDITABLE)
    try:
        reply = await client.post(
            os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
            json={"messages": [{"role": "system", "content": SYSTEM},
                               {"role": "user", "content": f"{brief}\n\nThe files as they are now:\n\n{shown}"}],
                  "max_tokens": 5000, "temperature": 0},
            headers={"user-agent": "agent-change-replay-bench"})
        reply.raise_for_status()
        data = reply.json()
        if data.get("x_tier") == "offline":
            raise NoAnswer("No model is available right now.")
        text = data["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise TypeError
    except httpx.TimeoutException as e:
        raise NoAnswer("The model took too long.") from e
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise NoAnswer("The model did not answer.") from e
    return text, str(data.get("x_label") or data.get("x_tier") or "language model")[:60]
