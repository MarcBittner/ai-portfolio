"""Reads and writes a visitor's own case as text, one fact on a line."""

import csv
import re

from .accounts import AccountError, normalise
from .rules import MAX_CHANNELS, compare_names


class SheetError(ValueError):
    pass


RESULTS = {"confirmed", "denied", "no answer"}


def parse(text: str) -> dict:
    case = {"payee": "", "amount": None, "account": "", "signers": [], "channels": [], "checks": []}
    if len(text) > 20_000:
        raise SheetError("That is more than 20,000 characters. Paste one case.")
    if "\0" in text:
        raise SheetError("The text holds characters that cannot be read.")
    checks = []
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        cells = [c.strip() for c in next(csv.reader([raw], skipinitialspace=True, delimiter="\t" if "\t" in raw else ","))]
        cells += [""] * (6 - len(cells))
        word, a, b, c, d = cells[0].lower(), *cells[1:5]
        # A comma inside a name or an amount belongs to it: "Bellmere Freight, Inc." or 250,000.
        rest = ", ".join(x for x in cells[1:] if x)
        most = {"account": 3, "channel": 5, "check": 5}.get(word)
        if word == "check" and a.lower() in ("name", "letter"):
            c, most = ", ".join(x for x in cells[3:] if x), None
        if most and any(cells[most:]):
            raise SheetError(f"Line {n}: too many commas. Nothing after \"{cells[most - 1][:40]}\" is read.")
        if word == "payee" and 0 < len(rest) <= 120:
            case["payee"] = rest
        elif word == "amount" and re.fullmatch(r"\$?([0-9]{1,12}|[0-9]{1,3}(, [0-9]{3}){1,3})", rest):
            case["amount"] = int(re.sub(r"[^0-9]", "", rest))
        elif word == "account":
            try:
                case["account"] = normalise(a, b) if b else normalise("", a)
            except AccountError as e:
                raise SheetError(f"Line {n}: {e}") from None
        elif word == "signer" and 0 < len(rest) <= 80:
            case["signers"].append(rest)
        elif word == "channel":
            _channel(case["channels"], n, a, b, c, d)
        elif word == "check":
            checks.append((n, a.lower(), b, c, d))
        else:
            raise SheetError(f"Line {n}: cannot read \"{raw.strip()[:40]}\". Start with payee, amount, account, signer, channel or check.")
    for part, ask in (("payee", "a payee"), ("amount", "an amount"), ("account", "an account"), ("signers", "a signer"), ("channels", "a channel")):
        if not case[part] and case[part] != 0:
            raise SheetError(f"The case has no line for {ask}.")
    keys = {k for k, *_ in case["channels"]}
    for key, _, set_by, _, _ in case["channels"]:
        if set_by and set_by not in keys:
            raise SheetError(f"Channel {key} was changed through {set_by}, which is not a channel of this case.")
    if len(checks) > 30:
        raise SheetError("At most 30 checks.")
    case["checks"] = [_check(case, keys, *row) for row in checks]
    return case


def _channel(channels, n, key, label, set_by, days):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", key) or not 0 < len(label) <= 80:
        raise SheetError(f"Line {n}: a channel needs a short key and a name, for example: channel, mail, Mailbox of Ann Field")
    if key in {c[0] for c in channels}:
        raise SheetError(f"Line {n}: channel {key} is there twice.")
    if len(channels) == MAX_CHANNELS:
        raise SheetError(f"At most {MAX_CHANNELS} channels.")
    if set_by.lower() == "service":
        channels.append((key, label, "", 0, True))
        return
    if days and not set_by:
        raise SheetError(f"Line {n}: say through which channel {key} was changed {days[:5]} days ago.")
    if set_by and not re.fullmatch(r"[0-9]{1,5}", days):
        raise SheetError(f"Line {n}: say how many days ago {key} was changed through {set_by}.")
    channels.append((key, label, set_by, int(days) if set_by else 9999, False))


def _check(case, keys, n, kind, channel, result, speaker):
    if channel not in keys:
        raise SheetError(f"Line {n}: {channel[:30] or 'an empty name'} is not a channel of this case.")
    fixed = next(fixed for key, _, _, _, fixed in case["channels"] if key == channel)
    if kind == "confirmation":
        if fixed:
            raise SheetError(f"Line {n}: a service cannot confirm for the payee. Use the mailbox or phone the answer came through.")
        if result.lower() not in RESULTS:
            raise SheetError(f"Line {n}: a confirmation is confirmed, denied or no answer.")
        return (kind, channel, result.lower(), speaker[:80], "")
    if kind == "name":
        if not fixed:
            raise SheetError(f"Line {n}: a name check comes from a channel marked as service.")
        return (kind, channel, compare_names(case["payee"], result), "", f"The bank returned: {result[:120]}")
    if kind in ("letter", "deposit"):
        good = compare_names(case["payee"], result) if kind == "letter" else "full"
        return (kind, channel, good, "", f"Letter names: {result[:120]}" if kind == "letter" else "Test deposit read back.")
    raise SheetError(f"Line {n}: a check is confirmation, name, letter or deposit.")
