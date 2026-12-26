"""Decides which matched passages an expert can still stand behind, and tests each exhibit entry against that."""
import re
from collections import Counter

from .lexer import read
from .match import covered, tiles

GAP = 14              # tokens that may differ inside one passage
LONG_RUN = 120        # tokens outside any public source
SWAP_RUN = 80         # in shorter code the same shape alone makes names pair up
MOST_WORDS = 4000     # of the comments at one passage; comparing them takes the square of this
MOST_TOKENS = 60_000  # a side; ordinary code of 250,000 characters has about 45,000
CITED_TOO_MUCH = 0.6  # an entry is too wide when less than this share of its code lines carries the match
# Round numbers, clock and byte sizes, and constants anybody can look up.
PLAIN_NUMBERS = {*range(-1, 11), 12, 14, 15, 16, 18, 20, 24, 25, 28, 29, 30, 31, 32, 36, 40, 45, 48, 50, 52, 60, 64, 72, 75, 80,
                 90, 99, 100, 120, 127, 128, 150, 180, 200, 250, 255, 256, 270, 300, 360, 365, 366, 400, 401, 403, 404, 443,
                 500, 512, 600, 999, 1000, 1024, 1440, 2000, 2048, 3000, 3600, 4096, 5000, 8080, 8192, 9999, 10000, 32767,
                 32768, 60000, 65535, 65536, 86400, 100000, 1e6, 86400000, 1e7, 1e8, 1e9, 2147483647, 1e-3, 1e-4, 1e-5, 1e-6,
                 1e-9, 0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.9, 0.95, 0.99, 1.1, 1.2, 1.25,
                 1.5, 2.5, 3.14, 3.1416, 3.14159, 3.141592653589793, 2.718281828, 1.414, 1.618, 9.81, 9.80665, 273.15, 1.8,
                 2.54, 0.3048, 1.609, 1.60934, 1.609344, 6371, 6378.137, 6371000, 111.32, 299792458}
MISSPELT = set("""accomodate acheive accross adress agian alot arguement begining beleive calender catagory cancelation
commited comparision concious contructor definately dependant diffrent dissapear embarass enviroment excercise existance
expereince familar foward freind goverment gaurantee hight immediatly independant intial interupt knowlege lenght libary
maintainance manuever mispell neccessary neccesary negociate noticable occassion occured occurence paramater parrallel
particularily perfomance persistant posession preceeding priviledge proccess programatically psuedo publically recieve
recieved recomend refered relevent reponse retreive seperate seperated seperator sucess successfull suprise temperture
thier threshhold tommorow transfered truely udpate untill usefull vaule verfiy wether wich writting""".split())
LEGAL = re.compile(r"\b(stole|stolen|steal\w*|theft|thief|infring\w*|plagiari\w*|misappropriat\w*|pirated?|deliberate(?:ly)?"
                   r"|intentional(?:ly)?|wilful(?:ly)?|willful(?:ly)?|knowingly|guilty|liable|obvious(?:ly)?|clearly|undoubtedly"
                   r"|certainly|undeniabl[ey]|proves?|proof)\b", re.I)


class TooMuch(ValueError):
    """The code would need more memory than a small server has."""


def date_of_lines(spec: str, count: int) -> list[str]:
    """'2021-03-01' for the whole file, or '1-40 2021-03-01; 41-60 2022-01-10'."""
    out = [""] * (count + 1)
    for part in filter(None, (p.strip() for p in spec.split(";"))):
        m = re.fullmatch(r"(?:(\d{1,6})\s*-\s*(\d{1,6})\s+)?(\d{4}-\d{2}-\d{2})", part)
        first, last = (int(m[1]), int(m[2])) if m[1] else (1, count)
        for n in range(max(first, 1), min(last, count) + 1):
            out[n] = m[3]
    return out


class Side:
    def __init__(self, files, language):
        self.files = files
        self.code, self.comments, self.dates = [], [], []
        for n, f in enumerate(files):
            code, comments = read(f["text"], language, n)
            self.code += code
            self.comments += comments
            if len(self.code) > MOST_TOKENS:
                raise TooMuch
            self.dates.append(date_of_lines(f.get("dates", ""), f["text"].count("\n") + 1))
        self.lines = {(t.file, t.line) for t in self.code}


def value(text):
    t = text.replace("_", "")
    try:
        return float(int(t.rstrip("uUlL"), 16)) if t[:2].lower() == "0x" else float(t.rstrip("fFdDlLuUmM"))
    except ValueError:
        return None


def ranges(lines, gap=1):
    """[3, 4, 6, 20] -> [[3, 6], [20, 20]]"""
    out = []
    for n in sorted(set(lines)):
        if out and n - out[-1][1] <= gap + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def period(days):
    """The date of these lines, or the first and the last one."""
    known = sorted({d for d in days if d})
    return " to ".join(dict.fromkeys(known[:1] + known[-1:]))


def words(comments):
    return [w.lower() for c in comments for w in re.findall(r"\w+(?:[':.]\w+)*", c.text)]


def shared_run(a, b, n=4):
    """The longest run of at least n words that both lists have."""
    best, last = (0, 0), {}
    for i, w in enumerate(a):
        now = {}
        for j, v in enumerate(b):
            if w == v:
                now[j] = last.get(j - 1, 0) + 1
                if now[j] > best[0]:
                    best = (now[j], i)
        last = now
    size, end = best
    return " ".join(a[end - size + 1:end + 1]) if size >= n else ""


class Check:
    def __init__(self, m):
        self.m, self.k = m, m["min_run"]
        self.ours, self.theirs = Side(m["ours"], m["language"]), Side(m["theirs"], m["language"])
        self.public = [(p, *read(p["text"], m["language"], 0)) for p in m["public"] if p["on"]]
        if sum(len(code) for _, code, _ in self.public) > MOST_TOKENS:
            raise TooMuch
        self.cover_ours = [covered(self.ours.code, code, self.k) for _, code, _ in self.public]
        self.cover_theirs = [covered(self.theirs.code, code, self.k) for _, code, _ in self.public]

    def label(self, i, j):
        for a, b in zip(self.cover_ours, self.cover_theirs, strict=True):
            if a[i] and b[j]:
                return "public"
        a, b = self.ours.code[i], self.theirs.code[j]
        mine, yours = self.ours.dates[a.file][a.line], self.theirs.dates[b.file][b.line]
        if yours and ((mine and yours < mine) or (self.m["access"] and yours < self.m["access"])):
            return "before"
        return "open"

    def passages(self):
        found, self.shortened = tiles(self.ours.code, self.theirs.code, self.k)
        self.matched = {self.spot(self.theirs, j + x) for _, j, n in found for x in range(n)}
        groups = []
        for i, j, n in sorted(found):
            pairs = [(i + x, j + x) for x in range(n)]
            if groups:
                a, b = groups[-1][-1]
                near = 0 < i - a <= GAP + 1 and 0 < j - b <= GAP + 1
                if near and self.together(a, i, b, j):
                    groups[-1] += pairs
                    continue
            groups.append(pairs)
        out = [self.judge(part) for g in map(self.trim, groups) if g for part in self.split(g)]
        order = {"stands": 0, "before": 1, "public": 2, "thin": 3}
        out.sort(key=lambda p: (order[p["verdict"]], -p["tokens"]))
        for n, p in enumerate(out, 1):
            p["id"] = f"P{n}"
        return out

    def trim(self, pairs):
        """Drops brackets at the edges that belong to the code around the passage."""
        norms = [self.ours.code[i].norm for i, _ in pairs]
        first, last = 0, len(pairs)
        while first < last and norms[first] in ("{", "}", ")", ";", ","):
            first += 1
        while last > first and norms[last - 1] == "}" and norms[first:last].count("}") > norms[first:last].count("{"):
            last -= 1
        return pairs[first:last]

    def together(self, a, i, b, j):
        return (self.ours.code[a].file == self.ours.code[i].file and self.theirs.code[b].file == self.theirs.code[j].file)

    def split(self, pairs):
        """Cuts a passage where a long part of it has another origin."""
        parts = []
        for pair in pairs:
            label = self.label(*pair)
            if parts and parts[-1][0] == label:
                parts[-1][1].append(pair)
            else:
                parts.append([label, [pair]])
        out = []
        for label, part in parts:
            if out and (len(part) < self.k or out[-1][0] == label or len(out[-1][1]) < self.k):
                if len(part) > len(out[-1][1]):
                    out[-1][0] = label
                out[-1][1] += part
            else:
                out.append([label, part])
        return [part for _, part in out]

    @staticmethod
    def spot(side, i):
        return side.code[i].file, side.code[i].line

    def marks(self, pairs, labels, note_ours, note_theirs):
        """What both sides share and no public source has. Each mark names its lines."""
        known_names, known_numbers, known_words = set(), set(), []
        for _, code, comments in self.public:
            known_names |= {t.text for t in code if t.kind in ("id", "str")}
            known_numbers |= {value(t.text) for t in code if t.kind == "num"}
            known_words.append(words(comments))
        names, numbers, texts, swap = {}, {}, {}, Counter()
        for (i, j), label in zip(pairs, labels, strict=True):
            a, b = self.ours.code[i], self.theirs.code[j]
            if label == "open" and a.kind == b.kind == "id":
                swap[a.text, b.text] += 1
            if a.text in known_names:
                continue
            if a.kind == "num" and b.kind == "num":
                v = value(a.text)
                if v is not None and v == value(b.text) and v not in PLAIN_NUMBERS and v not in known_numbers:
                    numbers.setdefault(a.text, []).append((a.line, b.line))
            elif a.text == b.text and a.kind == "id":
                after_dot = i and self.ours.code[i - 1].text in (".", "->", "::")
                if len(a.text) >= 8 and not after_dot and re.search(r"[a-z0-9][A-Z]|._.", a.text) and a.text[0].islower():
                    names.setdefault(a.text, []).append((a.line, b.line))
            elif a.text == b.text and a.kind == "str" and len(a.text) >= 12 and " " in a.text.strip("\"' "):
                texts.setdefault(a.text, []).append((a.line, b.line))
        out = []

        def add(kind, title, found, needed=1):
            if len(found) >= needed:
                spots = [s for v in found.values() for s in v]
                out.append({"kind": kind, "title": title.removesuffix("s") if len(found) == 1 else title, "items": list(found)[:12],
                            "ours": sorted({a for a, _ in spots}), "theirs": sorted({b for _, b in spots})})

        add("numbers", "the same unusual numbers", numbers)
        add("names", "the same invented names", names, 3)
        add("texts", "the same message text", texts)
        wa, wb = words(note_ours)[:MOST_WORDS], words(note_theirs)[:MOST_WORDS]
        run = shared_run(wa, wb)
        if run and not any(run in " ".join(w) for w in known_words):
            out.append({"kind": "comment", "title": "the same comment wording", "items": [run], "ours": [], "theirs": []})
        typos = sorted((set(wa) & set(wb) & MISSPELT) - {x for w in known_words for x in w})
        if typos:
            out.append({"kind": "typo", "title": "the same spelling mistake", "items": typos,
                        "ours": sorted({c.line for c in note_ours if set(words([c])) & set(typos)}),
                        "theirs": sorted({c.line for c in note_theirs if set(words([c])) & set(typos)})})
        free = labels.count("open")
        if free >= LONG_RUN:
            out.append({"kind": "order", "title": "a long run in the same order",
                        "items": [f"{free} tokens outside every public source"], "ours": [], "theirs": []})
        left, right = Counter(a for a, _ in swap), Counter(b for _, b in swap)
        changed = [(a, b) for a, b in swap if a != b]
        one_to_one = [(a, b) for a, b in swap if left[a] == right[b] == 1]
        if free >= SWAP_RUN and len(swap) >= 8 and 2 * len(changed) >= len(swap) and 10 * len(one_to_one) >= 9 * len(swap):
            out.append({"kind": "swap", "title": "names swapped one for one", "ours": [], "theirs": [],
                        "items": [f"{a} → {b}" for a, b in changed][:12],
                        "count": f"{len(one_to_one)} of {len(swap)}"})
        for m in out:  # three unusual numbers that all agree are more than one coincidence
            m["weight"] = 2 if m["kind"] == "numbers" and len(numbers) >= 3 else 1
        return out

    def comments_near(self, side, file, lines):
        """Comments inside the passage, and the ones directly above it."""
        first, last = lines[0], lines[-1]
        own = [c for c in side.comments if c.file == file and first <= c.line <= last]
        above = {c.line: c for c in side.comments if c.file == file}
        n = first - 1
        while n in above and (file, n) not in side.lines:
            own.insert(0, above[n])
            n -= 1
        return own

    def judge(self, pairs):
        a0, b0 = self.ours.code[pairs[0][0]], self.theirs.code[pairs[0][1]]
        labels = [self.label(*p) for p in pairs]
        lines_a = sorted({self.ours.code[i].line for i, _ in pairs})
        lines_b = sorted({self.theirs.code[j].line for _, j in pairs})
        found = self.marks(pairs, labels, self.comments_near(self.ours, a0.file, lines_a),
                           self.comments_near(self.theirs, b0.file, lines_b))
        size, public, before = len(pairs), labels.count("public"), labels.count("before")
        mostly_public = public * 2 >= size
        # Order and swapped names say nothing about the few lines somebody changed in public code.
        if before * 2 > size:
            verdict = "before"
        elif sum(m["weight"] for m in found) >= self.m["marks_needed"]:
            verdict = "stands"
        else:
            verdict = "public" if mostly_public else "thin"
        keep_a, keep_b = lines_a, lines_b
        if verdict == "stands" and public:
            mark_a, mark_b = {n for m in found for n in m["ours"]}, {n for m in found for n in m["theirs"]}
            free = [p for p, x in zip(pairs, labels, strict=True) if x == "open"]
            code_a, code_b = set(lines_a), set(lines_b)
            keep_a = sorted(({self.ours.code[i].line for i, _ in free} | mark_a) & code_a)
            keep_b = sorted(({self.theirs.code[j].line for _, j in free} | mark_b) & code_b)
        source = self.source_of(pairs) if public else None
        days = [self.ours.dates[a0.file][n] for n in lines_a]
        their_days = [self.theirs.dates[b0.file][n] for n in lines_b]
        old = [p for p, x in zip(pairs, labels, strict=True) if x == "before"]
        our_old = [self.ours.dates[a0.file][self.ours.code[i].line] for i, _ in old]
        older = old and {"theirs": max(self.theirs.dates[b0.file][self.theirs.code[j].line] for _, j in old),
                         "ours": min(our_old), "all": before == size}
        return {
            "verdict": verdict, "mostly_public": mostly_public, "tokens": size, "marks": found,
            "weight": sum(m["weight"] for m in found),
            "source": source and source["name"], "kind": source and source["kind"], "origin": source and source.get("source", ""),
            "public_share": round(100 * public / size),
            "ours": {"file": self.ours.files[a0.file]["name"], "lines": ranges(keep_a), "whole": [lines_a[0], lines_a[-1]],
                     "date": period(days)},
            "theirs": {"file": self.theirs.files[b0.file]["name"], "lines": ranges(keep_b),
                       "whole": [lines_b[0], lines_b[-1]], "date": period(their_days)},
            "public_lines": self.public_lines(pairs) if public else [], "older": older or None,
            "_ours": {(a0.file, n) for n in lines_a}, "_theirs": {(b0.file, n) for n in lines_b},
            "_keep_ours": {(a0.file, n) for n in keep_a}, "_keep_theirs": {(b0.file, n) for n in keep_b},
        }

    def source_of(self, pairs):
        def share(n):
            return sum(self.cover_ours[n][i] and self.cover_theirs[n][j] for i, j in pairs)
        return self.public[max(range(len(self.public)), key=share)][0]

    def public_lines(self, pairs):
        """The lines of the public source that this passage repeats, for the third column."""
        name = self.source_of(pairs)["name"]
        code = next(c for p, c, _ in self.public if p["name"] == name)
        hit = covered(code, [self.ours.code[i] for i, _ in pairs], self.k)
        return ranges(t.line for t, h in zip(code, hit, strict=True) if h)

    def lines_of(self, side, ref):
        for n, f in enumerate(side.files):
            if f["name"] == ref["file"]:
                return {(n, x) for x in range(ref["lines"][0], ref["lines"][1] + 1)} & side.lines
        return set()

    def entry(self, e, passages):
        mine, yours = self.lines_of(self.ours, e["ours"]), self.lines_of(self.theirs, e["theirs"])
        hits = [(len(p["_ours"] & mine) + len(p["_theirs"] & yours), p) for p in passages
                if p["_ours"] & mine and p["_theirs"] & yours]
        standing = [h for h in hits if h[1]["verdict"] == "stands"
                    and h[1]["_keep_ours"] & mine and h[1]["_keep_theirs"] & yours]
        best = max(standing or hits, key=lambda h: h[0], default=(0, None))[1]
        finding = best["verdict"] if best else "nothing"
        out = {"id": e["id"], "finding": finding, "passage": best and best["id"], "fix": None,
               "wording": sorted({w.lower() for w in LEGAL.findall(f"{e['what']} {e['reason']}")}),
               "also": [p["id"] for _, p in standing if p is not best]}
        stands, copied = finding == "stands", e["call"] == "copied"
        if copied and stands:
            whole = [p for _, p in standing]
            keep_a = {x for p in whole for x in p["_keep_ours"]}
            keep_b = {x for p in whole for x in p["_keep_theirs"]}
            fair = min(len(keep_a & mine) / len(mine), len(keep_b & yours) / len(yours))
            cut_off = len(keep_a & mine) / len(keep_a) < 0.9 or len(keep_b & yours) / len(keep_b) < 0.9
            if fair < CITED_TOO_MUCH or cut_off:
                lines = [sorted(n for f, n in s if (f, n) in s) for s in (keep_a, keep_b)]
                out |= {"status": "narrow", "why": "wide" if fair < CITED_TOO_MUCH else "short",
                        "fix": {"call": "copied", "ours": [lines[0][0], lines[0][-1]], "theirs": [lines[1][0], lines[1][-1]]}}
            else:
                out["status"] = "holds"
        elif copied:
            out |= {"status": "remove", "fix": {"call": finding}}
        elif stands:
            out |= {"status": "restore", "fix": {"call": "copied", "ours": best_span(best["_keep_ours"]),
                                                "theirs": best_span(best["_keep_theirs"])}}
        else:
            out["status"] = "holds"
        if out["status"] != "holds" and e["reason"].strip():
            out["status"] = "overruled"
        return out

    def run(self):
        passages = self.passages()
        entries = [self.entry(e, passages) for e in self.m["entries"]]
        cited = {e["passage"] for e in entries} | {x for e in entries for x in e["also"]}
        for p in passages:  # the public code that a surviving passage sits in
            pair = p["ours"]["file"], p["theirs"]["file"]
            around = [q["origin"] or q["source"] for q in [p, *passages]
                      if q["source"] and (q["ours"]["file"], q["theirs"]["file"]) == pair]
            p["near"] = around[0] if around and p["verdict"] == "stands" else None
        rank = {"stands": 4, "before": 3, "public": 2, "thin": 1}
        best = {}
        for p in passages:
            for spot in p["_theirs"]:
                v = p["verdict"]
                if v == "stands" and spot not in p["_keep_theirs"]:
                    v = "public"
                if rank[v] > rank.get(best.get(spot), 0):
                    best[spot] = v
        count = Counter(best.values())
        totals = {"accused": len(self.theirs.lines), "matched": len(best), "public": count["public"], "before": count["before"],
                  "thin": count["thin"], "left": count["stands"]}
        missing = [p["id"] for p in passages if p["verdict"] == "stands" and p["id"] not in cited]
        for p in passages:
            for key in [x for x in p if x.startswith("_")]:
                del p[key]
        return {"passages": passages, "entries": entries, "missing": missing, "totals": totals, "shortened": self.shortened}


def best_span(spots):
    lines = sorted(n for _, n in spots)
    return [lines[0], lines[-1]]


def check(matter: dict) -> dict:
    return Check(matter).run()
