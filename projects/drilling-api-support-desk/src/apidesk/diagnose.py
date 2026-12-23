"""Rules that find why a request fails or returns the wrong thing, fix it, and re-run it to prove the fix."""
from datetime import UTC, datetime
from difflib import get_close_matches
from urllib.parse import parse_qsl, urlencode, urlsplit

from . import mockapi, samples

ALIASES = {
    "wob": "weight_on_bit", "spp": "standpipe_pressure", "depth": "bit_depth", "time": "timestamp",
    "ts": "timestamp", "hook_load": "hookload", "wellid": "well_id", "well": "well_id", "offset": "skip",
    "per_page": "limit", "order": "sort", "from": "start_time", "to": "end_time",
}
GOALS = ("rows", "latest", "all")

SUGGESTIONS = {
    "auth": "Name the expected header format in the 401 body.",
    "path": "List the valid datasets in the 404 body.",
    "param": "Reject unknown query parameters and name the closest real one.",
    "time": "Return 422 for millisecond timestamps instead of an empty list.",
    "field": "In the 422 for an unknown field, suggest the real name and link the data definitions.",
    "limit": "State the maximum page size in the API reference, not only in the error.",
    "pages": "Return a next_skip value when more rows match than were sent.",
    "latest": "Document that results are oldest first, or add a /latest endpoint.",
    "well": "Show how to list the wells a key can read.",
}


def _closest(word: str, options) -> str | None:
    alias = ALIASES.get(word.lower())
    if alias in options:
        return alias
    hit = get_close_matches(word.lower(), list(options), n=1, cutoff=0.6)
    return hit[0] if hit else None


def _seconds(value: str) -> int | None:
    if value.isdigit():
        n = int(value)
        return n // 1000 if n > 10**11 else n
    try:
        when = datetime.fromisoformat(value)
    except ValueError:
        return None
    return int((when if when.tzinfo else when.replace(tzinfo=UTC)).timestamp())


def fix(url: str, auth: str, goal: str = "rows") -> dict:
    parts = urlsplit(url.strip())
    path = parts.path
    q = dict(parse_qsl(parts.query, keep_blank_values=True))
    found: list[dict] = []

    def add(code: str, cause: str, change: str) -> None:
        found.append({"code": code, "cause": cause, "change": change, "suggestion": SUGGESTIONS[code]})

    good_auth = f"API-Key {mockapi.API_KEY}"
    if auth.strip() != good_auth:
        add("auth", "The Authorization header must be the word API-Key, a space, then your key. "
            "Bearer and a bare key are both rejected.", "Send Authorization: API-Key <your key>")

    prefix = "/api/v1/data/"
    dataset = path.rsplit("/", 1)[-1]
    if path != prefix + dataset or dataset not in mockapi.DICTIONARY:
        guess = _closest(dataset, mockapi.DICTIONARY) or "wits"
        add("path", f"{path or '(empty)'} is not a dataset.", f"Use {prefix}{guess}")
        path = prefix + guess

    for name in [n for n in q if n not in mockapi.PARAMS]:
        guess = _closest(name, mockapi.PARAMS)
        value = q.pop(name)
        if guess and guess not in q:
            q[guess] = value
            add("param", f"The API has no parameter called {name}.", f"Rename {name} to {guess}")
        else:
            add("param", f"The API has no parameter called {name}.", f"Remove {name}")

    for name in ("start_time", "end_time"):
        if name not in q:
            continue
        secs = _seconds(q[name])
        if secs is None:
            add("time", f"{name} is not a time the API can read.", f"Remove {name}")
            del q[name]
        elif str(secs) != q[name]:
            how = "is in milliseconds" if q[name].isdigit() else "is a date string"
            add("time", f"{name} {how}. The API expects unix seconds.", f"{name}={secs}")
            q[name] = str(secs)

    if "fields" in q:
        wanted = [f.strip() for f in q["fields"].split(",") if f.strip()]
        fixed = []
        for f in wanted:
            real = f if f in mockapi.FIELDS else _closest(f, mockapi.FIELDS)
            if real != f:
                add("field", f"There is no field called {f}.", f"Use {real}" if real else f"Remove {f}")
            if real and real not in fixed:
                fixed.append(real)
        if fixed:
            q["fields"] = ",".join(fixed)
        else:
            del q["fields"]

    if "sort" in q and q["sort"].lstrip("-") not in mockapi.FIELDS:
        sign = "-" if q["sort"].startswith("-") else ""
        real = _closest(q["sort"].lstrip("-"), mockapi.FIELDS) or "timestamp"
        add("field", f"Cannot sort by {q['sort'].lstrip('-')}.", f"sort={sign}{real}")
        q["sort"] = sign + real

    if "limit" in q:
        n = int(q["limit"]) if q["limit"].isdigit() else 0
        if not 1 <= n <= mockapi.MAX_LIMIT:
            add("limit", f"limit must be between 1 and {mockapi.MAX_LIMIT}.", f"limit={mockapi.MAX_LIMIT}")
            q["limit"] = str(mockapi.MAX_LIMIT)

    if q.get("well_id") not in mockapi.WELLS:
        near = _closest(q.get("well_id", ""), mockapi.WELLS) if q.get("well_id") else None
        add("well", "well_id is missing or is not a well this key can read.",
            f"well_id={near}" if near else "Ask which well they mean: " + ", ".join(mockapi.WELLS))
        if near:
            q["well_id"] = near

    if goal == "latest" and (q.get("sort") != "-timestamp" or q.get("limit") != "1" or "skip" in q):
        add("latest", "Results come back oldest first, so the first row is the oldest reading, not the current one.",
            "sort=-timestamp and limit=1")
        q.update(sort="-timestamp", limit="1")
        q.pop("skip", None)

    paginate = False
    fixed_url = f"{path}?{urlencode(q, safe=',:')}"
    status, body = mockapi.call(fixed_url, good_auth)
    if goal == "all" and status == 200:
        q.pop("skip", None)
        q["limit"] = str(mockapi.MAX_LIMIT)
        fixed_url = f"{path}?{urlencode(q, safe=',:')}"
        status, body = mockapi.call(fixed_url, good_auth)
        if body["total_matching"] > mockapi.MAX_LIMIT:
            paginate = True
            add("pages", f"One reply holds at most {mockapi.MAX_LIMIT} rows and "
                f"{body['total_matching']} rows match.", "Request page after page, raising skip each time")

    proof = verify(fixed_url, goal, paginate)
    return {
        "findings": found,
        "fixed_url": fixed_url,
        "fixed_auth": good_auth,
        "paginate": paginate,
        "proof": proof,
        "python": samples.python(fixed_url, paginate),
        "javascript": samples.javascript(fixed_url, paginate),
    }


def verify(url: str, goal: str, paginate: bool) -> dict:
    """Run the corrected request and check that it gives what the developer asked for."""
    auth = f"API-Key {mockapi.API_KEY}"
    status, body = mockapi.call(url, auth)
    if status != 200:
        return {"ok": False, "status": status, "rows": 0, "note": body["error"]}
    rows = body["count"]
    while paginate and rows < body["total_matching"]:
        rows += mockapi.call(f"{url}&skip={rows}", auth)[1]["count"]
    note = f"{rows} of {body['total_matching']} matching rows received"
    ok = rows > 0
    if goal == "all":
        ok = ok and rows == body["total_matching"]
    if goal == "latest" and ok:
        well = dict(parse_qsl(urlsplit(url).query))["well_id"]
        newest = mockapi.DATA[well][-1]["timestamp"]
        got = body["records"][0].get("timestamp", newest)
        ok = got == newest
        note = "Newest reading received" if ok else "Not the newest reading"
    return {"ok": ok, "status": status, "rows": rows, "note": note if ok or rows else "No rows match this request"}
