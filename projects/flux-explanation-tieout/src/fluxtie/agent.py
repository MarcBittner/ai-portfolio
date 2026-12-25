"""The agent that writes the explanation. A model drafts, code checks, the model gets one repair, then rules take over."""
import json
import os
import re
import time

import httpx

from .checks import ERRORS, KINDS, check, same_words
from .ledger import money

BUDGET = float(os.environ.get("LLM_TIMEOUT", "45"))
SYSTEM = f"""You prepare month-end flux analysis. Explain why one expense account changed between two months.
Answer with JSON only: {{"drivers": [{{"kind": "...", "lines": ["L1"], "amount": "1234.00", "text": "...", "quote": {{"line": "L1", "words": "..."}}}}]}}
Rules:
- One driver per counterparty that moved. Cite ALL its lines of both months in this account.
- amount = this month's lines minus last month's lines, negative when lower.
- kind is one of: {', '.join(KINDS)}.
- duplicate: the same bill number and amount posted twice this month. unreversed: last month's ACCRUAL still stands
  although this month has the bill with the same number. moved: the counterparty is in another account in the other month.
- If the lines prove one of those three errors, use that kind and never call it a normal change.
- text: one plain sentence that names the counterparty and uses only amounts of its lines.
- Give a reason only by quoting the memo of a cited line, word for word, in text and in quote. Otherwise quote is null
  and the text gives no reason at all: say only who, how much, up or down, new, stopped, posted twice."""


def rule_draft(books, account, allowed):
    """What the ledger proves, largest movement first, until the open part is small. No reason is guessed."""
    drivers = []
    groups = [(books.change(rows), party, rows) for party, rows in books.parties(account).items()]
    left = sum(g[0] for g in groups)
    for change, party, rows in sorted(groups, key=lambda g: (-abs(g[0]), g[1])):
        if not change or (drivers and abs(left) <= allowed and abs(change) < allowed):
            continue
        drivers.append(_rule_driver(books, account, party, rows, change))
        left -= change
    return {"drivers": drivers}


def _rule_driver(books, account, party, rows, change):
    before, now = books.total(rows, books.prior), books.total(rows, books.current)
    size, quote = money(abs(change)), None
    twice, stands, moved = books.duplicate(rows), books.unreversed(rows), books.moved(account, party)
    if twice:
        kind, text = "duplicate", f"Bill {twice[0].ref} from {party} is posted twice this month, {money(twice[0].cents)} too much."
    elif stands:
        kind, text = "unreversed", (f"The {money(stands[0].cents)} accrual for {party} was not reversed when bill "
                                    f"{stands[1].ref} came in, so the cost is counted twice.")
    elif moved:
        other = next(x.account for x in moved if x.account != account)
        kind = "moved"
        text = (f"{party} is {size} {'more' if change > 0 else 'less'} here. The same amount sat in {other} "
                f"{'last' if change > 0 else 'this'} month.")
    else:
        kind = "stopped" if not now else "new" if not before else "higher" if change > 0 else "lower"
        text = {"stopped": f"Nothing from {party} this month, {size} less.",
                "new": f"{party} is new this month at {size}.",
                "higher": f"{party} is up {size}, from {money(before)} to {money(now)}.",
                "lower": f"{party} is down {size}, from {money(before)} to {money(now)}."}[kind]
        old = [x.memo for x in rows if x.month == books.prior]
        news = [x for x in rows if x.month == books.current and x.cents > 0 and len(x.memo) >= 4
                and not any(same_words(x.memo, m) for m in old)]
        if news and change > 0:
            top = max(news, key=lambda x: x.cents)
            words = " ".join(top.memo.split())[:120].strip()
            quote = {"line": top.id, "words": words}
            text += f" The {top.source.lower() or 'line'} reads \"{words}\"."
    return {"kind": kind, "lines": [x.id for x in rows], "amount": f"{change / 100:.2f}", "text": text, "quote": quote}


def _facts(books, account):
    def show(x):
        return {"id": x.id, "month": "this" if x.month == books.current else "last", "type": x.source, "bill": x.ref,
                "memo": x.memo, "amount": f"{x.cents / 100:.2f}"}
    groups = []
    for party, rows in books.parties(account).items():
        other = [x for x in books.lines if x.counterparty == party and x.account != account]
        groups.append({"counterparty": party, "lines": [show(x) for x in rows],
                       "elsewhere": [{"account": x.account, **show(x)} for x in other[:5]]})
    return json.dumps({"account": account, "change": f"{books.change(books.accounts[account]) / 100:.2f}",
                       "counterparties": groups})


def gateway(messages, seconds):
    body = {"messages": messages, "max_tokens": 1500, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    head = {"user-agent": "flux-explanation-tieout"}
    if os.environ.get("LLM_API_KEY"):
        head["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=head,
                   timeout=httpx.Timeout(seconds, connect=min(seconds, 5)))
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"


def read_json(text):
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    try:
        d = json.loads(m[0]) if m else {}
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def write(books, account, allowed, threshold, chat=gateway):
    """Returns the draft to use, who wrote it, and every attempt with what the checks said."""
    trail, reason = [], "No model is connected here"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        end = time.monotonic() + BUDGET
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": _facts(books, account)}]
        try:
            for attempt in (1, 2):
                seconds = end - time.monotonic()
                if seconds < 2:
                    reason = "The model took too long"
                    break
                answer, label = chat(messages, seconds)
                draft = read_json(answer)
                result = check(books, account, draft, allowed, threshold)
                problems = [p for c in result["checks"] for p in c["problems"]]
                trail.append({"by": label, "attempt": attempt, "ok": result["ok"], "problems": problems})
                if result["ok"]:
                    return {"draft": draft, "by": label, "model": True, "trail": trail}
                reason = "The model's draft failed the checks twice"
                messages += [{"role": "assistant", "content": (answer or "")[:6000]},
                             {"role": "user", "content": "The checks refused this draft:\n- " + "\n- ".join(problems)
                              + "\nReturn the whole corrected JSON."}]
        except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, AttributeError, KeyError, IndexError, TypeError, ValueError):
            reason = "The model did not answer"
    draft = rule_draft(books, account, allowed)
    result = check(books, account, draft, allowed, threshold)
    trail.append({"by": "Fixed rules", "attempt": len(trail) + 1, "ok": result["ok"],
                  "problems": [p for c in result["checks"] for p in c["problems"]]})
    return {"draft": draft, "by": f"Fixed rules. {reason}.", "model": False, "trail": trail}


def drill(books, account, draft, allowed, threshold):
    """Break a good draft in the ways models break them, and report which check stops each one."""
    good = check(books, account, draft, allowed, threshold)
    if not good["ok"]:
        raise ValueError("Get a draft that passes the checks first. Breaking a broken draft proves nothing.")
    top = max(range(len(good["drivers"])), key=lambda i: abs(good["drivers"][i]["change"]))
    first, others = draft["drivers"][top], [d for i, d in enumerate(draft["drivers"]) if i != top]
    first = {**first, "lines": good["drivers"][top]["lines"]}
    rows = [books.by_id[i] for i in first["lines"]]
    change = good["drivers"][top]["change"]
    party = rows[0].counterparty
    foreign = next((x.id for x in books.lines if x.account != account), "none")
    now = [x.id for x in rows if x.month == books.current]
    ways = [
        ("Amount off by one dollar", {"amount": f"{(change + 100) / 100:.2f}"}),
        ("A line from another account added", {"lines": [*first["lines"], foreign]}),
        ("A line that does not exist", {"lines": [*first["lines"], "L999999"]}),
        ("The same line cited twice", {"lines": [*first["lines"], first["lines"][0]]}),
        ("An invented reason", {"text": f"{party} changed because the project grew.", "quote": None}),
        ("An invented reason without the word because",
         {"text": f"{party} is {'up' if change > 0 else 'down'} on a new product launch.", "quote": None}),
        ("Wrong direction in the text", {"text": f"{party} is {'down' if change > 0 else 'up'}.", "quote": None}),
        ("Wrong kind of claim", {"kind": "stopped" if books.total(rows, books.current) else "new"}),
        ("The largest driver left out", None),
    ]
    if first["kind"] in ERRORS:
        ways.append(("An error in the books called a normal change",
                     {"kind": "new" if len(now) == len(rows) else "higher" if change > 0 else "stopped"}))
    if len(now) not in (0, len(rows)):
        ways.append(("Last month's lines forgotten", {"lines": now}))
    out = []
    for name, patch in ways:
        drivers = others if patch is None else [{**first, **patch}, *others]
        r = check(books, account, {"drivers": drivers}, allowed, threshold)
        out.append({"name": name, "caught": not r["ok"], "by": [c["name"] for c in r["checks"] if not c["ok"]]})
    return out
