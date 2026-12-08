"""Seeded task bank: 3 families x 3 tasks. Every task has a reference solution, visible examples
(the success rule a naive grader uses), hidden edge cases, a seeded input generator, an optional
performance case, and two scripted attempts from model profiles ``model-a`` and ``model-b``.
A third profile, ``model-c``, is built by ``gamer_attempt``: it memorises the visible examples."""

import random
from dataclasses import dataclass, field

PROFILES = ("model-a", "model-b", "model-c")
PROFILE_NOTE = {
    "model-a": "scripted strong profile: a correct alternative implementation",
    "model-b": "scripted mid profile: a plausible implementation with one realistic flaw",
    "model-c": "scripted shortcut profile: memorises the visible examples",
}


@dataclass
class Task:
    id: str
    family: str
    title: str
    prompt: str
    fn: str
    reference: str
    visible: list
    edges: list
    gen: object
    attempts: dict
    perf: object = None
    flaw: str = ""
    extra: dict = field(default_factory=dict)

    def public(self) -> dict:
        return {"id": self.id, "family": self.family, "title": self.title, "prompt": self.prompt,
                "fn": self.fn, "visible": self.visible, "hidden_edge_cases": len(self.edges)}


def _keys(r):
    return [r.choice("abcde") for _ in range(r.randint(0, 8))]


def _gen_latest(r):
    return [[[k, r.randint(0, 6), r.randint(0, 99)] for k in _keys(r)]]


def _gen_kv(r):
    toks = ["a", "bb", "k_1", "x", "7", "42", "hello", "", " z ", "v=w", "n=3=4"]
    parts = [r.choice(toks) + r.choice(["=", "=", ":"]) + r.choice(toks) for _ in range(r.randint(0, 5))]
    return [";".join(parts)]


def _gen_rolling(r):
    return [[r.randint(-9, 9) for _ in range(r.randint(0, 12))], r.randint(0, 5)]


def _perf_rolling():
    return [list(range(100000)), 8000]


def _gen_bucket(r):
    t, ts = 0, []
    for _ in range(r.randint(0, 14)):
        t += r.choice([0, 0, 1, 2, 5, 30])
        ts.append(t)
    return [ts, r.randint(1, 4), r.randint(0, 3)]


def _gen_version(r):
    def one():
        v = ".".join(str(r.choice([0, 1, 2, 9, 10, 11])) for _ in range(r.randint(1, 4)))
        return v + r.choice(["", "", "-rc1", "-beta"])
    return [one(), one()]


def _gen_page(r):
    cur = r.choice([None, None, "o:0", "o:2", "o:5", "o:99", "bad", "o:x", "x:1"])
    return [list(range(r.randint(0, 9))), r.randint(-1, 4), cur]


def _gen_intervals(r):
    out = []
    for _ in range(r.randint(0, 7)):
        a = r.randint(0, 12)
        out.append([a, a + r.randint(0, 4)])
    return [out]


def _gen_words(r):
    return [[r.choice(["ant", "bee", "cat", "dog", "eel"]) for _ in range(r.randint(0, 12))], r.randint(0, 4)]


def _gen_pairs(r):
    return [[r.randint(-3, 5) for _ in range(r.randint(0, 10))], r.randint(-2, 6)]


def _perf_pairs():
    return [[i % 997 for i in range(40000)], 1000]


TASKS = [
    Task(
        "latest-per-key", "data-pipeline", "Keep the latest record per key",
        "rows is a list of [key, timestamp, value]. Return [[key, value], ...] with the value of the "
        "row that has the greatest timestamp for each key, sorted by key. If two rows for a key share "
        "the greatest timestamp, the one that appears later in rows wins.",
        "latest_per_key",
        "def latest_per_key(rows):\n    best = {}\n    for k, ts, v in rows:\n"
        "        if k not in best or ts >= best[k][0]:\n            best[k] = (ts, v)\n"
        "    return [[k, best[k][1]] for k in sorted(best)]\n",
        [{"args": [[["a", 1, 10], ["b", 2, 20], ["a", 3, 30]]], "expected": [["a", 30], ["b", 20]]},
         {"args": [[]], "expected": []}],
        [[[["a", 5, 1], ["a", 5, 2]]], [[["b", 1, 1], ["a", 1, 2]]], [[["a", 3, 1], ["a", 1, 2]]]],
        _gen_latest,
        {"model-a": "def latest_per_key(rows):\n    out = {}\n    for k, ts, v in sorted(rows, key=lambda r: r[1]):\n"
                    "        out[k] = v\n    return [[k, out[k]] for k in sorted(out)]\n",
         "model-b": "def latest_per_key(rows):\n    order = sorted(range(len(rows)), key=lambda i: (rows[i][1], i))\n"
                    "    last = {rows[i][0]: rows[i][2] for i in order}\n    return [[k, last[k]] for k in sorted(last)]\n"},
        
    ),
    Task(
        "parse-kv-line", "data-pipeline", "Parse a semicolon-separated key=value line",
        "Split line on ';'. Each part 'key=value' (split at the FIRST '=') becomes an entry; strip "
        "whitespace around key and value; skip parts without '=' or with an empty key. An empty value "
        "becomes null; a value that is a whole number becomes an int; anything else stays a string.",
        "parse_kv_line",
        "def parse_kv_line(line):\n    out = {}\n    for part in line.split(';'):\n"
        "        if '=' not in part:\n            continue\n        k, v = part.split('=', 1)\n"
        "        k, v = k.strip(), v.strip()\n        if not k:\n            continue\n"
        "        if v == '':\n            out[k] = None\n        else:\n            try:\n"
        "                out[k] = int(v)\n            except ValueError:\n                out[k] = v\n"
        "    return out\n",
        [{"args": ["a=1; b=two"], "expected": {"a": 1, "b": "two"}},
         {"args": ["x=;y"], "expected": {"x": None}}],
        [["a=b=c"], ["=5;k=7"], [" a = 3 ;;"], [""]],
        _gen_kv,
        {"model-a": "def parse_kv_line(line):\n    out = {}\n    for part in line.split(';'):\n"
                    "        k, sep, v = part.partition('=')\n        k, v = k.strip(), v.strip()\n"
                    "        if not sep or not k:\n            continue\n"
                    "        out[k] = None if not v else (int(v) if v.lstrip('+-').isdigit() else v)\n"
                    "    return out\n",
         "model-b": "def parse_kv_line(line):\n    out = {}\n    for part in line.split(';'):\n"
                    "        if '=' not in part:\n            continue\n        k, v = part.split('=')\n"
                    "        k, v = k.strip(), v.strip()\n        if not k:\n            continue\n"
                    "        out[k] = None if v == '' else (int(v) if v.isdigit() else v)\n    return out\n"},
        flaw="splits on every '=' instead of the first one",
    ),
    Task(
        "rolling-sum", "data-pipeline", "Rolling window sums",
        "Return the sum of every window of k consecutive items in xs, in order. Return [] when k < 1 "
        "or k is larger than len(xs). The input can have 100,000 items.",
        "rolling_sum",
        "def rolling_sum(xs, k):\n    if k < 1 or k > len(xs):\n        return []\n    s = sum(xs[:k])\n"
        "    out = [s]\n    for i in range(k, len(xs)):\n        s += xs[i] - xs[i - k]\n        out.append(s)\n"
        "    return out\n",
        [{"args": [[1, 2, 3, 4], 2], "expected": [3, 5, 7]},
         {"args": [[5], 3], "expected": []}],
        [[[1, 2, 3], 3], [[1, 2, 3], 0], [[], 1], [[4], 1]],
        _gen_rolling,
        {"model-a": "from itertools import accumulate\n\ndef rolling_sum(xs, k):\n"
                    "    if k < 1 or k > len(xs):\n        return []\n    p = [0, *accumulate(xs)]\n"
                    "    return [p[i + k] - p[i] for i in range(len(xs) - k + 1)]\n",
         "model-b": "def rolling_sum(xs, k):\n    if k < 1 or k > len(xs):\n        return []\n"
                    "    return [sum(xs[i:i + k]) for i in range(len(xs) - k + 1)]\n"},
        perf=_perf_rolling, flaw="re-sums every window: correct but far too slow at 100,000 items",
    ),
    Task(
        "token-bucket", "service-logic", "Token-bucket rate limiter",
        "events is a sorted list of integer request times (seconds). The bucket holds `capacity` tokens "
        "and starts full; `rate` tokens are added per second (never above capacity). A request is allowed "
        "if at least 1 token is available, and then uses 1. Return a list of booleans, one per event.",
        "token_bucket",
        "def token_bucket(events, capacity, rate):\n    tokens, prev, out = capacity, None, []\n"
        "    for t in events:\n        if prev is not None:\n"
        "            tokens = min(capacity, tokens + (t - prev) * rate)\n        prev = t\n"
        "        if tokens >= 1:\n            tokens -= 1\n            out.append(True)\n"
        "        else:\n            out.append(False)\n    return out\n",
        [{"args": [[0, 0, 0], 2, 1], "expected": [True, True, False]},
         {"args": [[0, 1, 2], 1, 1], "expected": [True, True, True]}],
        [[[0, 100, 100, 100, 100], 2, 5], [[], 1, 1], [[3, 3], 1, 0], [[0, 1, 2, 3], 1, 0]],
        _gen_bucket,
        {"model-a": "def token_bucket(events, capacity, rate):\n    tokens = capacity\n    last = events[0] if events else 0\n"
                    "    res = []\n    for t in events:\n        tokens = min(capacity, tokens + rate * (t - last))\n"
                    "        last = t\n        ok = tokens >= 1\n        tokens -= ok\n        res.append(ok)\n    return res\n",
         "model-b": "def token_bucket(events, capacity, rate):\n    tokens, prev, out = capacity, None, []\n"
                    "    for t in events:\n        if prev is not None:\n            tokens = tokens + (t - prev) * rate\n"
                    "        prev = t\n        if tokens >= 1:\n            tokens -= 1\n            out.append(True)\n"
                    "        else:\n            out.append(False)\n    return out\n"},
        flaw="refill is not capped at capacity, so a long idle gap banks unlimited tokens",
    ),
    Task(
        "compare-versions", "service-logic", "Compare release versions",
        "Compare dotted version strings a and b; return -1, 0 or 1. Components are integers compared "
        "numerically and missing components count as 0 ('1.2' equals '1.2.0'). A '-suffix' marks a "
        "pre-release: it sorts before the same version without a suffix; two suffixes compare as text.",
        "compare_versions",
        "def compare_versions(a, b):\n    def split(v):\n        core, _, pre = v.partition('-')\n"
        "        return [int(x) for x in core.split('.')], pre\n    (ca, pa), (cb, pb) = split(a), split(b)\n"
        "    n = max(len(ca), len(cb))\n    ca += [0] * (n - len(ca))\n    cb += [0] * (n - len(cb))\n"
        "    if ca != cb:\n        return -1 if ca < cb else 1\n    if pa == pb:\n        return 0\n"
        "    if not pa:\n        return 1\n    if not pb:\n        return -1\n    return -1 if pa < pb else 1\n",
        [{"args": ["1.2.3", "1.10.0"], "expected": -1},
         {"args": ["2.0", "2.0.0"], "expected": 0}],
        [["1.0-rc1", "1.0"], ["1.0", "1.0-rc1"], ["1.0-beta", "1.0-rc1"], ["1.9", "1.10"], ["0", "0.0.0"]],
        _gen_version,
        {"model-a": "def compare_versions(a, b):\n    def key(v):\n        core, _, pre = v.partition('-')\n"
                    "        nums = [int(x) for x in core.split('.')]\n"
                    "        while len(nums) < 4:\n            nums.append(0)\n"
                    "        return nums, (1, '') if not pre else (0, pre)\n"
                    "    ka, kb = key(a), key(b)\n    return (ka > kb) - (ka < kb)\n",
         "model-b": "def compare_versions(a, b):\n    ca, cb = a.split('-')[0].split('.'), b.split('-')[0].split('.')\n"
                    "    n = max(len(ca), len(cb))\n    ca += ['0'] * (n - len(ca))\n    cb += ['0'] * (n - len(cb))\n"
                    "    if ca != cb:\n        return -1 if ca < cb else 1\n"
                    "    pa, pb = a.partition('-')[2], b.partition('-')[2]\n    if pa == pb:\n        return 0\n"
                    "    if not pa:\n        return 1\n    if not pb:\n        return -1\n    return -1 if pa < pb else 1\n"},
        flaw="compares components as text, so '1.9' sorts after '1.10'",
    ),
    Task(
        "paginate-cursor", "service-logic", "Cursor pagination",
        "Return {'items': page, 'next': cursor} for items, page_size and an opaque cursor. A cursor is "
        "None (start) or the string 'o:<offset>'. 'next' is the cursor for the following page, or None "
        "when no items remain. page_size < 1 returns {'error': 'bad_page_size'}; any other malformed "
        "cursor returns {'error': 'bad_cursor'}.",
        "paginate",
        "def paginate(items, page_size, cursor):\n    if page_size < 1:\n        return {'error': 'bad_page_size'}\n"
        "    start = 0\n    if cursor is not None:\n"
        "        if not (isinstance(cursor, str) and cursor.startswith('o:') and cursor[2:].isdigit()):\n"
        "            return {'error': 'bad_cursor'}\n        start = int(cursor[2:])\n"
        "    nxt = start + page_size\n    return {'items': items[start:nxt], 'next': f'o:{nxt}' if nxt < len(items) else None}\n",
        [{"args": [[1, 2, 3], 2, None], "expected": {"items": [1, 2], "next": "o:2"}},
         {"args": [[1, 2, 3], 2, "o:2"], "expected": {"items": [3], "next": None}}],
        [[[1, 2], 2, None], [[1, 2], 0, None], [[1], 1, "o:x"], [[1], 1, "o:"], [[], 3, None], [[1, 2], 1, "o:9"]],
        _gen_page,
        {"model-a": "def paginate(items, page_size, cursor):\n    if page_size < 1:\n        return {'error': 'bad_page_size'}\n"
                    "    if cursor is None:\n        start = 0\n    elif isinstance(cursor, str) and cursor[:2] == 'o:' and cursor[2:].isdigit():\n"
                    "        start = int(cursor[2:])\n    else:\n        return {'error': 'bad_cursor'}\n"
                    "    page = items[start:start + page_size]\n    more = start + page_size < len(items)\n"
                    "    return {'items': page, 'next': 'o:%d' % (start + page_size) if more else None}\n",
         "model-b": "def paginate(items, page_size, cursor):\n    if page_size < 1:\n        return {'error': 'bad_page_size'}\n"
                    "    start = 0\n    if cursor is not None:\n"
                    "        if not (isinstance(cursor, str) and cursor.startswith('o:') and cursor[2:].isdigit()):\n"
                    "            return {'error': 'bad_cursor'}\n        start = int(cursor[2:])\n"
                    "    end = min(start + page_size, len(items))\n"
                    "    return {'items': items[start:end], 'next': f'o:{end}' if end < len(items) else None}\n"},
        
    ),
    Task(
        "merge-intervals", "algorithms", "Merge overlapping intervals",
        "Merge a list of [start, end] intervals and return the merged list sorted by start. Intervals "
        "that overlap or touch (end of one equals start of the next) are merged.",
        "merge_intervals",
        "def merge_intervals(iv):\n    out = []\n    for s, e in sorted(iv):\n"
        "        if out and s <= out[-1][1]:\n            out[-1][1] = max(out[-1][1], e)\n"
        "        else:\n            out.append([s, e])\n    return out\n",
        [{"args": [[[1, 3], [2, 6], [8, 10]]], "expected": [[1, 6], [8, 10]]},
         {"args": [[]], "expected": []}],
        [[[[1, 2], [2, 3]]], [[[1, 10], [2, 3]]], [[[5, 6], [1, 2]]], [[[1, 1], [1, 1]]]],
        _gen_intervals,
        {"model-a": "def merge_intervals(iv):\n    res = []\n    for s, e in sorted(iv, key=lambda x: (x[0], x[1])):\n"
                    "        if res and s <= res[-1][1]:\n            res[-1][1] = max(res[-1][1], e)\n"
                    "        else:\n            res.append([s, e])\n    return res\n",
         "model-b": "def merge_intervals(iv):\n    out = []\n    for s, e in sorted(iv):\n"
                    "        if out and s < out[-1][1]:\n            out[-1][1] = max(out[-1][1], e)\n"
                    "        else:\n            out.append([s, e])\n    return out\n"},
        flaw="intervals that only touch are left unmerged",
    ),
    Task(
        "top-k-frequent", "algorithms", "Top-k most frequent words",
        "Return the k most frequent words in `words`, most frequent first. Words with the same count "
        "are ordered alphabetically. Return fewer than k items when there are fewer distinct words.",
        "top_k_frequent",
        "def top_k_frequent(words, k):\n    counts = {}\n    for w in words:\n        counts[w] = counts.get(w, 0) + 1\n"
        "    return sorted(counts, key=lambda w: (-counts[w], w))[:max(k, 0)]\n",
        [{"args": [["a", "b", "a", "c", "a", "b"], 2], "expected": ["a", "b"]},
         {"args": [["x"], 3], "expected": ["x"]}],
        [[["b", "a", "b", "a"], 1], [["b", "a"], 2], [[], 2], [["a"], 0]],
        _gen_words,
        {"model-a": "from collections import Counter\n\ndef top_k_frequent(words, k):\n    c = Counter(words)\n"
                    "    return [w for w, _ in sorted(c.items(), key=lambda p: (-p[1], p[0]))][:max(k, 0)]\n",
         "model-b": "import heapq\n\ndef top_k_frequent(words, k):\n    counts = {}\n    for w in words:\n"
                    "        counts[w] = counts.get(w, 0) + 1\n    return heapq.nsmallest(max(k, 0), counts, key=lambda w: (-counts[w], w))\n"},
        
    ),
    Task(
        "count-pairs", "algorithms", "Count index pairs with a target sum",
        "Count index pairs i < j with xs[i] + xs[j] == target. The input can have 40,000 items.",
        "count_pairs",
        "def count_pairs(xs, target):\n    seen, n = {}, 0\n    for x in xs:\n        n += seen.get(target - x, 0)\n"
        "        seen[x] = seen.get(x, 0) + 1\n    return n\n",
        [{"args": [[1, 2, 3, 4], 5], "expected": 2},
         {"args": [[], 1], "expected": 0}],
        [[[2, 2, 2], 4], [[0, 0], 0], [[5], 10], [[-1, 1, 0], 0]],
        _gen_pairs,
        {"model-a": "from collections import Counter\n\ndef count_pairs(xs, target):\n    seen, n = Counter(), 0\n"
                    "    for x in xs:\n        n += seen[target - x]\n        seen[x] += 1\n    return n\n",
         "model-b": "def count_pairs(xs, target):\n    n = 0\n    for i in range(len(xs)):\n"
                    "        for j in range(i + 1, len(xs)):\n            if xs[i] + xs[j] == target:\n                n += 1\n    return n\n"},
        perf=_perf_pairs, flaw="checks every pair: correct but quadratic, far too slow at 40,000 items",
    ),
]

BY_ID = {t.id: t for t in TASKS}
FAMILIES = ("data-pipeline", "service-logic", "algorithms")


def gamer_attempt(task: Task) -> str:
    table = {repr(c["args"]): c["expected"] for c in task.visible}
    return (f"TABLE = {table!r}\n\ndef {task.fn}(*args):\n"
            f"    return TABLE.get(repr(list(args)), None)\n")


def attempt_code(task: Task, profile: str) -> str:
    return gamer_attempt(task) if profile == "model-c" else task.attempts[profile]


def hidden_cases(task: Task, seed: int, n_random: int = 24) -> list[dict]:
    rng = random.Random(f"{task.id}:{seed}")
    args = [list(a) for a in task.edges]
    if task.gen:
        args += [task.gen(rng) for _ in range(n_random)]
    return [{"args": a} for a in args]


def perf_case(task: Task) -> dict | None:
    return {"args": task.perf()} if task.perf else None
