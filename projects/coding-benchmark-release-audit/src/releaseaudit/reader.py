"""Second reader: does the issue ask for what this test checks? A model may answer; code checks the answer."""
import ast
import http.client
import json
import os
import re
import urllib.request

SYSTEM = ("You review coding benchmarks. Decide whether the numbered issue text requires exactly what the test checks. "
          'Reply with JSON only: {"verdict": "stated" or "not_stated", "line": number or null, '
          '"quote": "words copied from that line", "reason": "one short sentence"}. '
          "Use not_stated when a patch could follow every line of the issue and still fail the test.")


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("`", "")).lower().strip()


def expected_values(test: str) -> list[str]:
    out = []
    for node in ast.walk(ast.parse(test)):
        if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
            value = node.test.comparators[0]
            out.append(value.value if isinstance(value, ast.Constant) and isinstance(value.value, str) else ast.unparse(value))
    return out


def by_rules(issue: list[str], test: str, note: str) -> dict:
    line = None
    for value in expected_values(test):
        line = next((i for i, text in enumerate(issue, 1) if _plain(value) in _plain(text)), None)
        if line is None:
            return {"source": "rules", "verdict": "not_found", "line": None, "note": note,
                    "reason": f"The test expects {value}. No line of the issue contains that, but it may still follow "
                              "from the issue. Read the issue yourself."}
    if line is None:
        return {"source": "rules", "verdict": "unclear", "line": None, "note": note,
                "reason": "The test compares no fixed value, so there is nothing to look up. Read the issue yourself."}
    return {"source": "rules", "verdict": "stated", "line": line, "note": note,
            "reason": f"Line {line} of the issue contains the expected value word for word."}


def problem(answer: dict, issue: list[str], rules: dict) -> str:
    verdict, line, quote = answer.get("verdict"), answer.get("line"), answer.get("quote")
    if verdict not in ("stated", "not_stated"):
        return "it gave no verdict"
    if not isinstance(answer.get("reason"), str):
        return "it gave no reason"
    if verdict == "not_stated":
        return f"line {rules['line']} does contain the expected value" if rules["verdict"] == "stated" else ""
    if type(line) is not int or not 1 <= line <= len(issue):
        return "it named a line that does not exist"
    if not isinstance(quote, str) or len(quote.split()) < 3 or _plain(quote) not in _plain(issue[line - 1]):
        return f"its quote is not in line {line}"
    return ""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    """Ask an OpenAI-compatible gateway. x_tier and x_label are optional extras that name the model that answered."""
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 200}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "coding-benchmark-release-audit"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def read(issue: list[str], test: str, visitor: str = "", chat=gateway) -> dict:
    if chat is None or (chat is gateway and not os.environ.get("LLM_GATEWAY_URL")):
        return by_rules(issue, test, "No model is connected.")
    rules = by_rules(issue, test, "")
    prompt = "Issue:\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(issue, 1)) + f"\n\nTest:\n{test}"
    try:
        text, label = chat(SYSTEM, prompt, visitor)
    except (OSError, http.client.HTTPException, RuntimeError, LookupError, TypeError, ValueError, AttributeError):
        return {**rules, "note": "The model did not answer."}
    try:
        answer = json.loads(text[text.index("{"):text.rindex("}") + 1])
        fault = problem(answer, issue, rules)
    except (ValueError, AttributeError):
        fault = "it was not valid JSON"
    if fault:
        return {**rules, "note": f"Model answer rejected: {fault}."}
    stated = answer["verdict"] == "stated"
    checked = f"Code found its quote in line {answer['line']}." if stated else "Code found no line that contradicts it."
    return {"source": "model", "verdict": answer["verdict"], "line": answer["line"] if stated else None,
            "reason": answer["reason"][:300], "note": f"Answered by {label}. {checked}"}
