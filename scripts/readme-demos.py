#!/usr/bin/env python3
"""Keep the README "Live demos" table, catalog.json and scripts/live-urls.json
listing every project under projects/ that has a live demo.

    python3 scripts/readme-demos.py            # report what is missing, exit 1 if anything is
    python3 scripts/readme-demos.py --write    # add the missing rows and entries
    python3 scripts/readme-demos.py --write --probe   # only add projects whose URL answers 200

Existing rows and entries are never rewritten; missing ones are appended.
Projects with no live demo go in scripts/not-live-demos.txt (one slug per line, "# reason" allowed).
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
CATALOG = os.path.join(ROOT, "catalog.json")
LIVE_URLS = os.path.join(ROOT, "scripts", "live-urls.json")
NOT_LIVE = os.path.join(ROOT, "scripts", "not-live-demos.txt")
ROW_RX = re.compile(r"^\| (\d+) \| \*\*(?:\[)?([a-z0-9][a-z0-9._-]*)(?:\]\([^)]*\))?\*\* \|", re.M)
LLM_RX = re.compile(r"openrouter|chat/completions|llm_client|call_model", re.I)


def projects() -> list[str]:
    d = os.path.join(ROOT, "projects")
    return sorted(p for p in os.listdir(d) if os.path.isdir(os.path.join(d, p)) and not p.startswith("."))


def not_live() -> set[str]:
    if not os.path.exists(NOT_LIVE):
        return set()
    return {l.split("#")[0].strip() for l in open(NOT_LIVE) if l.split("#")[0].strip()}


def summary(slug: str) -> str:
    path = os.path.join(ROOT, "projects", slug, "README.md")
    if not os.path.exists(path):
        return slug
    for para in re.split(r"\n\s*\n", open(path, encoding="utf-8").read()):
        p = para.strip()
        if not p or p.startswith(("#", "[!", "!", "|", "```", "<", "-", "*", "Live", "**Live")):
            continue
        p = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"\s+", " ", p)).replace("**", "").replace("`", "")
        sentences = re.findall(r".+?[.!?](?=\s|$)", p) or [p]
        out = sentences[0]
        if len(out) < 90 and len(sentences) > 1:
            out += " " + sentences[1].strip()
        return out.replace("|", "/").strip()
    return slug


def stack(slug: str) -> str:
    base = os.path.join(ROOT, "projects", slug)
    files: list[str] = []
    for dp, dns, fns in os.walk(base):
        dns[:] = [d for d in dns if d not in ("node_modules", ".git", "tests", "__pycache__")]
        files += [os.path.join(dp, f) for f in fns]
    names = {os.path.basename(f) for f in files}

    def has(rx: re.Pattern[str], exts: tuple[str, ...]) -> bool:
        for f in files:
            if f.endswith(exts):
                try:
                    if rx.search(open(f, encoding="utf-8", errors="ignore").read()):
                        return True
                except OSError:
                    pass
        return False

    if "go.mod" in names:
        parts = ["Go"]
    elif "Gemfile" in names:
        parts = ["Ruby on Rails"]
    elif "package.json" in names and has(re.compile(r'"next"'), ("package.json",)):
        parts = ["Next.js"]
    elif has(re.compile(r"fastapi", re.I), (".txt", ".toml", ".py")):
        parts = ["FastAPI"]
    elif has(re.compile(r"flask", re.I), (".txt", ".toml", ".py")):
        parts = ["Flask"]
    else:
        parts = ["Python"]
    if any(f.endswith((".html", ".tsx", ".jsx")) for f in files):
        parts.append("UI")
    if has(LLM_RX, (".py", ".ts", ".js", ".go", ".rb")):
        parts.append("LLM")
    return " · ".join(parts)


def answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "readme-demos"}), timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def with_counts(readme: str) -> str:
    total = len(ROW_RX.findall(readme))
    n = len(projects())
    readme = re.sub(r"All \d+ (services|demos) run as", f"All {total} demos run as", readme)
    return re.sub(r"\[!\[Projects: \d+\]\(https://img\.shields\.io/badge/projects-\d+-blueviolet\)\]",
                  f"[![Projects: {n}](https://img.shields.io/badge/projects-{n}-blueviolet)]", readme)


def main() -> int:
    write = "--write" in sys.argv
    probe = "--probe" in sys.argv
    readme = open(README, encoding="utf-8").read()
    catalog = json.load(open(CATALOG))
    live_urls = json.load(open(LIVE_URLS))
    in_catalog = {c["name"]: c for c in catalog}
    rows = {m.group(2) for m in ROW_RX.finditer(readme)}
    skip = not_live()

    wanted = [p for p in projects() if p not in skip]
    url = {p: live_urls.get(p) or in_catalog.get(p, {}).get("url") or f"https://{p}.demo.tanglement.ai" for p in wanted}
    missing = [p for p in wanted if p not in rows or p not in in_catalog or p not in live_urls]
    if probe and missing:
        with concurrent.futures.ThreadPoolExecutor(16) as ex:
            ok = dict(zip(missing, ex.map(lambda p: answers(url[p]), missing)))
        for p in missing:
            if not ok[p]:
                print(f"not live, left out: {p} {url[p]}")
        missing = [p for p in missing if ok[p]]

    for p in missing:
        what = [n for n, have in (("README", p in rows), ("catalog", p in in_catalog), ("live-urls", p in live_urls)) if not have]
        print(f"missing {p}: {', '.join(what)}")
    if not write:
        return 1 if missing or with_counts(readme) != readme else 0
    if not missing:
        counted = with_counts(readme)
        if counted != readme:
            open(README, "w", encoding="utf-8").write(counted)
            print("README counts updated")
        return 0

    tags = {p: in_catalog[p]["tag"] if p in in_catalog else summary(p) for p in missing}
    for p in missing:
        if p not in in_catalog:
            catalog.append({"name": p, "tag": tags[p], "url": url[p]})
        if p not in live_urls:
            live_urls[p] = url[p]

    new_rows = [p for p in missing if p not in rows]
    if new_rows:
        lines = readme.split("\n")
        numbered = [i for i, l in enumerate(lines) if ROW_RX.match(l)]
        last = numbered[-1]
        n = int(lines[last].split("|")[1])
        add = []
        for p in new_rows:
            n += 1
            add.append(f"| {n} | **{p}** | {tags[p]} | {stack(p)} | [open ↗]({url[p]}) | [README](projects/{p}/README.md) |")
        lines[last + 1:last + 1] = add
        readme = "\n".join(lines)
    readme = with_counts(readme)
    total = len(ROW_RX.findall(readme))

    open(README, "w", encoding="utf-8").write(readme)
    json.dump(catalog, open(CATALOG, "w"), indent=2, ensure_ascii=False)
    open(CATALOG, "a").write("\n")
    json.dump(live_urls, open(LIVE_URLS, "w"), indent=1, ensure_ascii=False)
    open(LIVE_URLS, "a").write("\n")
    print(f"added {len(missing)}; README rows now {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
