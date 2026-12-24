"""What each source promised to send, and how a file becomes rows of one shape.

Nothing here guesses: a renamed column, an unknown batch number or an empty file becomes a question with
the evidence next to it, and the rows it touches stay out until a person answers.
"""

import contextlib
import csv
import io
import json
import math
import re
from collections import defaultdict
from datetime import UTC, datetime

MAX_ROWS = 3000
TESTS = {"Endotoxin": "EU/mL", "Particles": "per mL"}
COLD_LIMIT_C = 8.0
COLUMNS = (
    "feed",
    "record_id",
    "version",
    "is_deleted",
    "batch_id",
    "kind",
    "happened_at",
    "label",
    "amount",
    "limit_max",
    "unit",
    "src_file",
    "src_row",
)

# source column -> type. Types ending in "?" may be blank. "drop" is personal data: read past, never stored.
FEEDS = {
    "planning": {
        "label": "Planning orders",
        "owner": "the planning system team",
        "how": "change feed from the planning database",
        "key": "order_id",
        "version": "lsn",
        "batch": "batch",
        "delete": ("op", "d"),
        "columns": {
            "op": "text",
            "lsn": "int",
            "order_id": "text",
            "batch": "text",
            "product": "text",
            "units": "int",
            "status": "text",
            "changed_at": "time",
        },
    },
    "filling": {
        "label": "Filling line",
        "owner": "the filling line engineer",
        "how": "JSON from the line's API",
        "key": "step_id",
        "version": "rev",
        "batch": "lot",
        "delete": None,
        "columns": {"step_id": "text", "rev": "int", "lot": "text", "units_good": "int", "finished_at": "time"},
    },
    "lab": {
        "label": "Lab results",
        "owner": "the lab data manager",
        "how": "CSV file drop",
        "key": "sample_id",
        "version": "revision",
        "batch": "batch_no",
        "delete": None,
        "columns": {
            "sample_id": "text",
            "revision": "int",
            "batch_no": "text",
            "test": "text",
            "result": "number",
            "unit": "text",
            "limit_max": "number",
            "reported_at": "time",
        },
    },
    "coldstore": {
        "label": "Cold-store logger",
        "owner": "the cold-store site lead",
        "how": "CSV export from the device",
        "key": "trip_id",
        "version": "seq",
        "batch": "pallet_label",
        "delete": None,
        "columns": {"trip_id": "text", "seq": "int", "pallet_label": "text", "left_at": "time", "max_temp_c": "number"},
    },
    "complaints": {
        "label": "Patient complaints",
        "owner": "the complaints team",
        "how": "connector to the help desk tool",
        "key": "ticket",
        "version": "update_no",
        "batch": "lot_text",
        "delete": ("action", "erase"),
        "columns": {
            "ticket": "text",
            "update_no": "int",
            "action": "text",
            "lot_text": "text",
            "product_text": "text?",
            "category": "text",
            "opened_at": "time",
            "patient_name": "drop",
            "patient_dob": "drop",
            "message": "drop",
        },
    },
}


def parse(text: str) -> tuple[list[str], list[tuple[int, dict | str]]]:
    """Columns found, and (line number, row) pairs. A row that is a string is the reason it cannot be read."""
    body = text.lstrip("\ufeff")
    if not body.strip():
        return [], []
    if body.lstrip()[0] in "{[":
        cols, rows = {}, []
        for n, line in enumerate(body.splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                row = None
            if not isinstance(row, dict):
                rows.append((n, "not one JSON object on one line"))
                continue
            cols |= dict.fromkeys(str(k) for k in row)
            rows.append((n, {str(k): v for k, v in row.items()}))
        return list(cols), rows
    reader = csv.reader(io.StringIO(body))
    rows, cols = [], None
    try:
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            if cols is None:
                cols = [c.strip() for c in cells]
                continue
            rows.append(
                (
                    reader.line_num,
                    dict(zip(cols, cells, strict=True))
                    if len(cells) == len(cols)
                    else f"has {len(cells)} values, the header has {len(cols)}",
                )
            )
    except csv.Error:
        rows.append((reader.line_num, "is not valid CSV"))
    return cols or [], rows


def convert(value, kind: str):
    """The typed value, or ValueError with a reason that does not repeat the value of a personal column."""
    blank = value is None or (isinstance(value, str) and not value.strip())
    if blank:
        if kind.endswith("?"):
            return None
        raise ValueError("is blank")
    kind = kind.rstrip("?")
    shown = str(value).strip()[:40]
    if isinstance(value, bool | list | dict):
        raise ValueError(f"is '{shown}', not a single value")
    if kind == "text":
        return str(value).strip()[:200]
    if kind == "time":
        try:
            t = datetime.fromisoformat(str(value).strip())
            return (t.astimezone(UTC) if t.tzinfo else t).replace(tzinfo=None)
        except (ValueError, OverflowError):
            raise ValueError(f"is '{shown}', not a date and time") from None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"is '{shown}', not a number") from None
    if not math.isfinite(number) or abs(number) > 1e15:
        raise ValueError(f"is '{shown}', not a usable number")
    if kind == "int":
        if number != int(number) or number < 0:
            raise ValueError(f"is '{shown}', not a whole number")
        return int(number)
    return number


def batch_digits(text: str | None) -> str | None:
    """EB-26-0317, 260317 and EB260317-P1 all mean batch 260317."""
    m = re.fullmatch(r"(?:EB)?[\s-]*(\d{2})[\s-]*(\d{4})(?:-P\d+)?", (text or "").strip(), re.I)
    return m[1] + m[2] if m else None


def batch_name(digits: str) -> str:
    return f"EB-{digits[:2]}-{digits[2:]}"


def one_slip(a: str, b: str) -> str | None:
    """How a person could have typed b as a, when one slip explains it."""
    if len(a) != len(b):
        return None
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    if len(diff) == 1:
        return "one digit different"
    if len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]:
        return "two digits swapped"
    return None


def words(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def canonical(feed: str, name: str, line: int, row: dict, rename: dict[str, str]) -> dict:
    spec = FEEDS[feed]
    source = {k: row.get(rename.get(k, k)) for k in spec["columns"]}
    deleted = bool(spec["delete"]) and str(source[spec["delete"][0]] or "").strip().lower() == spec["delete"][1]
    needed = {spec["key"], spec["version"]} if deleted else set(spec["columns"])
    got = {}
    for col, kind in spec["columns"].items():
        if kind == "drop" or col not in needed:
            continue
        try:
            got[col] = convert(source[col], kind)
        except ValueError as why:
            raise ValueError(f"{rename.get(col, col)} {why}") from None
    out = dict.fromkeys(COLUMNS) | {
        "feed": feed,
        "record_id": got[spec["key"]],
        "version": got[spec["version"]],
        "is_deleted": deleted,
        "src_file": name,
        "src_row": line,
        "batch_text": got.get(spec["batch"]),
        "product_text": None,
    }
    if deleted:
        return out
    if feed == "planning":
        out |= {
            "kind": "order",
            "happened_at": got["changed_at"],
            "label": got["product"],
            "amount": got["units"],
            "unit": got["status"],
        }
    elif feed == "filling":
        out |= {
            "kind": "filled",
            "happened_at": got["finished_at"],
            "label": "Filled",
            "amount": got["units_good"],
            "unit": "units",
        }
    elif feed == "lab":
        if got["test"] not in TESTS:
            raise ValueError(f"test is '{got['test'][:40]}', the agreed tests are {' and '.join(TESTS)}")
        if got["unit"] != TESTS[got["test"]]:
            raise ValueError(f"unit is '{got['unit'][:40]}', {got['test']} is agreed in {TESTS[got['test']]}")
        out |= {
            "kind": "lab test",
            "happened_at": got["reported_at"],
            "label": got["test"],
            "amount": got["result"],
            "limit_max": got["limit_max"],
            "unit": got["unit"],
        }
    elif feed == "coldstore":
        out |= {
            "kind": "shipped",
            "happened_at": got["left_at"],
            "label": "Left the cold store",
            "amount": got["max_temp_c"],
            "limit_max": COLD_LIMIT_C,
            "unit": "°C",
        }
    else:
        out |= {
            "kind": "complaint",
            "happened_at": got["opened_at"],
            "label": got["category"],
            "product_text": got["product_text"],
        }
    return out


def finding(id_, kind, title, evidence, owner, ask, options, decisions) -> dict:
    chosen = decisions.get(id_)
    return {
        "id": id_,
        "kind": kind,
        "title": title,
        "evidence": evidence,
        "owner": owner,
        "ask": ask,
        "options": options,
        "chosen": chosen if chosen in {o["value"] for o in options} else None,
    }


def option(value, label, why="") -> dict:
    return {"value": value, "label": label, "why": why}


def number_range(values: list) -> str:
    return f"{min(values):,g} to {max(values):,g}"


def spread(rows, column, kind) -> tuple[int, list]:
    ok = []
    for _, row in rows:
        if isinstance(row, dict) and column in row:
            with contextlib.suppress(ValueError):
                ok.append(convert(row[column], kind))
    return len(ok), ok


def read_columns(f: dict, cols: list, rows: list, past: list, decisions: dict) -> tuple[dict | None, list]:
    """The renames to apply (None holds the file back) and the questions about its columns."""
    spec, found, rename = FEEDS[f["feed"]], [], {}
    wanted = [c for c, kind in spec["columns"].items() if kind not in ("drop",) and not kind.endswith("?")]
    missing = [c for c in wanted if c not in cols]
    extra = [c for c in cols if c not in spec["columns"]]
    hold = False
    for col in missing:
        kind, options = spec["columns"][col], []
        before = [v for p in past if p["feed"] == f["feed"] for v in spread(parse(p["text"])[1], col, kind)[1]]
        evidence = [f"{f['name']} has no column {col}. Every earlier file had it."]
        for e in extra[:4]:
            n, values = spread(rows, e, kind)
            if n and n == len(rows) and e not in rename.values():
                why = f"{n} of {len(rows)} values fit"
                if kind in ("int", "number") and before:
                    why += f"; they run {number_range(values)}, earlier files ran {number_range(before)}"
                options.append(option(e, f"Read {e} as {col}", why))
        options.append(option("hold", "Hold this file back", f"{len(rows)} rows stay out of the load"))
        got = finding(
            f"renamed:{f['feed']}:{col}",
            "renamed",
            f"{spec['label']}: column {col} is gone",
            evidence,
            spec["owner"],
            f"Your file {f['name']} no longer has the column {col}"
            + (f" and has a new one, {extra[0]}" if extra else "")
            + ". Is it the same measure in the same unit, and from which date?",
            options,
            decisions,
        )
        found.append(got)
        if got["chosen"] in (None, "hold"):
            hold = True
        else:
            rename[col] = got["chosen"]
    offered = bool(missing)
    left = [e for e in extra if e not in rename.values()]
    if left and not (offered and hold):
        names = ", ".join(e[:40] for e in left[:6])
        found.append(
            finding(
                f"new:{f['feed']}:{names}",
                "new_column",
                f"{spec['label']}: new column {names}",
                [
                    "It is not in the agreement for this feed. Its values are not shown here, "
                    "because they may be personal."
                ],
                spec["owner"],
                f"What is in the new column {names}, and does it hold anything about a person?",
                [option("drop", "Leave the column out", "nothing from it is stored")],
                decisions,
            )
        )
    return (None if hold else rename), found


def read(tonight: list[dict], earlier: list[dict], decisions: dict) -> dict:
    """Rows ready to load for both sets of files, the questions, and a line per file."""
    findings, summary, past_rows, new_files = [], [], [], []
    for f in earlier:
        past_rows.append([canonical(f["feed"], f["name"], n, r, {}) for n, r in parse(f["text"])[1]])
    seen_questions, total = set(), 0

    def ask(items):
        for q in items:
            if q["id"] not in seen_questions:
                seen_questions.add(q["id"])
                findings.append(q)

    for f in tonight:
        spec = FEEDS[f["feed"]]
        cols, rows = parse(f["text"])
        total += len(rows)
        if total > MAX_ROWS:
            raise ValueError(f"Tonight's files hold more than {MAX_ROWS} rows. Send a smaller sample.")
        good, bad = [], []
        rename, questions = read_columns(f, cols, rows, earlier, decisions) if rows else ({}, [])
        ask(questions)
        if rename is not None:
            for n, row in rows:
                try:
                    good.append(
                        canonical(f["feed"], f["name"], n, row, rename)
                        if isinstance(row, dict)
                        else bad.append(f"Line {n}: {row}")
                    )
                except ValueError as why:
                    bad.append(f"Line {n}: {why}")
        good = [g for g in good if g]
        if bad:
            ask(
                [
                    finding(
                        f"rows:{f['feed']}:{f['name']}",
                        "rows",
                        f"{f['name']}: {len(bad)} of {len(rows)} rows cannot be read",
                        bad[:8],
                        spec["owner"],
                        f"In {f['name']}, please correct and resend: " + "; ".join(bad[:4]) + ".",
                        [option("hold", "Hold these rows back", f"the other {len(good)} rows load")],
                        decisions,
                    )
                ]
            )
        new_files.append(good)
        summary.append({"name": f["name"], "feed": f["feed"], "label": spec["label"], "rows": len(rows)})

    for feed, spec in FEEDS.items():
        if not any(s["rows"] for s in summary if s["feed"] == feed):
            counts = [len(parse(p["text"])[1]) for p in earlier if p["feed"] == feed]
            sent = next((s["name"] for s in summary if s["feed"] == feed), None)
            ask(
                [
                    finding(
                        f"empty:{feed}",
                        "empty",
                        f"{spec['label']}: " + (f"{sent} has no rows" if sent else "no file came"),
                        [f"The last {len(counts)} files had {', '.join(map(str, counts))} rows."],
                        spec["owner"],
                        f"{sent or 'Your file'} "
                        + ("came with no rows" if sent else "did not come")
                        + ". Did nothing happen this week, or did the export stop?",
                        [
                            option(
                                "load",
                                "Load without it and show the gap",
                                "batches it could change say so in their answer",
                            )
                        ],
                        decisions,
                    )
                ]
            )

    known = {}
    for rows in past_rows + new_files:
        for r in rows:
            digits = batch_digits(r["batch_text"])
            if r["kind"] == "order" and digits:
                known[digits] = r["label"]
    shipped = {
        batch_digits(r["batch_text"]): r["happened_at"]
        for rows in past_rows + new_files
        for r in rows
        if r["kind"] == "shipped"
    }

    def resolve(rows, may_ask):
        kept = []
        for r in rows:
            digits = batch_digits(r["batch_text"])
            if r["is_deleted"] or digits in known:
                r["batch_id"] = batch_name(digits) if digits and not r["is_deleted"] else None
                kept.append(r)
            elif may_ask:
                q = unmatched(r, digits, known, shipped, decisions)
                ask([q])
                if q["chosen"]:
                    r["batch_id"] = None if q["chosen"] == "none" else q["chosen"]
                    kept.append(r)
        return kept

    past_rows = [resolve(rows, False) for rows in past_rows]
    new_files = [resolve(rows, True) for rows in new_files]

    versions = defaultdict(list)
    for past, files in ((True, past_rows), (False, new_files)):
        for rows in files:
            for r in rows:
                versions[r["feed"], r["record_id"], r["version"]].append((past, r))
    clash = set()
    for (feed, rid, version), copies in versions.items():
        contents = {content(r) for _, r in copies}
        if len(contents) > 1:
            clash.add((feed, rid, version))
            spec = FEEDS[feed]
            ask(
                [
                    finding(
                        f"conflict:{feed}:{rid}:{version}",
                        "conflict",
                        f"{spec['label']}: {rid} version {version} came with two different contents",
                        [f"{r['src_file']} line {r['src_row']}: {describe(r)}" for _, r in copies[:4]],
                        spec["owner"],
                        f"{rid} was sent twice as version {version} with different values. Which one is right? "
                        "Please resend it with a higher version.",
                        [option("hold", "Hold tonight's copies back", "what production holds stays as it is")],
                        decisions,
                    )
                ]
            )
    new_files = [[r for r in rows if (r["feed"], r["record_id"], r["version"]) not in clash] for rows in new_files]
    for s, rows in zip(summary, new_files, strict=True):
        s["ready"] = len(rows)
    return {"earlier": past_rows, "tonight": new_files, "findings": findings, "files": summary}


def content(r: dict) -> tuple:
    return tuple(r[c] for c in COLUMNS[3:11])


def describe(r: dict) -> str:
    if r["is_deleted"]:
        return "deleted"
    parts = [r["batch_id"] or "no batch", r["label"]]
    if r["amount"] is not None:
        parts.append(f"{r['amount']:,g} {r['unit'] or ''}".strip())
    return ", ".join(p for p in parts if p)


def unmatched(r: dict, digits: str | None, known: dict, shipped: dict, decisions: dict) -> dict:
    spec, options = FEEDS[r["feed"]], []
    for k in known if digits else ():
        slip = one_slip(digits, k)
        if slip:
            why, score = [slip], 1 if slip.startswith("two") else 0
            if r["product_text"]:
                same = words(r["product_text"]) == words(known[k])
                why.append("same product" if same else f"other product ({known[k]})")
                score += 4 * same
            if r["kind"] in ("complaint",):
                left = shipped.get(k)
                fits = left is not None and left <= r["happened_at"]
                why.append(
                    f"shipped {left:%-d %B}, before the complaint" if fits else "not shipped before the complaint"
                )
                score += 2 * fits
            options.append((score, option(batch_name(k), f"It is {batch_name(k)}", ", ".join(why))))
    options = [o for _, o in sorted(options, key=lambda x: -x[0])[:4]]
    options.append(option("none", "Load it without a batch", "it will not show under any batch"))
    typed = (r["batch_text"] or "")[:40]
    evidence = [f"{r['src_file']} line {r['src_row']}: {r['label']}, {r['happened_at']:%-d %B}."]
    if r["product_text"]:
        evidence.append(f"The ticket names the product {r['product_text']}.")
    return finding(
        f"unmatched:{r['feed']}:{r['record_id']}",
        "unmatched",
        f"{spec['label']}: {r['record_id']} names batch {typed}, which does not exist",
        evidence,
        spec["owner"],
        f"{r['record_id']} names batch {typed}. Please check the number on the pack and correct it.",
        options,
        decisions,
    )
