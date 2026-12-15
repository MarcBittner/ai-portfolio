#!/usr/bin/env python3
"""python3 scripts/demo-lint.py projects/<slug>-demo : D6/D9 checks for a plan B demo. Exit 1 on any violation."""
import json, os, re, sys

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "coverage", "vendor", "__pycache__", ".venv", "target", "tmp", "log"}
TEST_DIRS = {"e2e", "tests", "test", "__tests__", "spec", "playwright-report", "test-results"}
FE_EXT = {".html", ".htm", ".js", ".jsx", ".mjs", ".ts", ".tsx", ".vue", ".svelte", ".css", ".scss", ".erb", ".haml", ".slim"}
TEXT_EXT = FE_EXT | {".py", ".go", ".md", ".json", ".yml", ".yaml", ".txt", ".rb", ".sh", ".tf", ".conf", ".toml", ".cs", ".svg"}
IMG = re.compile(r"""<img[^>]+src=["']?https?://|url\(\s*["']?https?://|https?://[^\s"'()<>]+\.(?:png|jpe?g|gif|webp|avif|svg|ico)\b""", re.I)
BANNED = [(re.compile(p, re.I), n) for p, n in [(r"fallback", "fallback"), (r"qwen", "qwen"), (r"small[ -]model", "small model")]]
LOCAL = re.compile(r"localhost|127\.0\.0\.1", re.I)


def walk(root, skip_tests):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not (skip_tests and x in TEST_DIRS)]
        for f in files:
            yield os.path.join(d, f)


def is_fe(path):
    n = os.path.basename(path).lower()
    if os.path.splitext(n)[1] not in FE_EXT:
        return False
    return not re.search(r"\.(test|spec)\.|\.config\.|\.d\.ts$|\.min\.", n)


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (UnicodeDecodeError, OSError):
        return ""


def lint(proj):
    errs = []
    walkf = os.path.join(proj, "verify-walk.json")
    for req in ("Dockerfile", "oracle.conf", "verify-walk.json"):
        if not os.path.isfile(os.path.join(proj, req)):
            errs.append(f"missing {req}")
    company = ""
    if os.path.isfile(walkf):
        try:
            data = json.load(open(walkf, encoding="utf-8"))
            company = str(data.get("company") or data.get("name") or "").strip()
        except Exception as e:
            errs.append(f"verify-walk.json unreadable: {e}")
        if not company:
            errs.append("verify-walk.json has no company")
    if company:
        line = f"Independent portfolio demo built for {company}; not affiliated with {company} and not their product."
        readme = read(os.path.join(proj, "README.md"))
        if not re.search(rf"^#+\s*Why this fits {re.escape(company)}\b", readme, re.I | re.M):
            errs.append(f"README lacks a 'Why this fits {company}' section")
        if not re.search(r"^#+\s*Technical details\b", readme, re.I | re.M):
            errs.append("README lacks a 'Technical details' section")
        if line not in readme:
            errs.append("README lacks the D9 affiliation line")
    fe = [p for p in walk(proj, True) if is_fe(p)]
    text = {p: read(p) for p in fe}
    if company and not any(line in t for t in text.values()):
        errs.append("front-end source lacks the D9 affiliation line")
    if not any(re.search("synthetic", t, re.I) for t in text.values()):
        errs.append("front-end source never says 'synthetic'")
    for p, t in text.items():
        rel = os.path.relpath(p, proj)
        for rx, name in BANNED:
            if rx.search(t):
                errs.append(f"{rel}: contains '{name}'")
        if LOCAL.search(t):
            errs.append(f"{rel}: contains localhost or 127.0.0.1")
        if IMG.search(t):
            errs.append(f"{rel}: remote image URL")
    for p in walk(proj, False):
        n = os.path.basename(p)
        if "logo" in n.lower():
            errs.append(f"{os.path.relpath(p, proj)}: file named *logo*")
        if os.path.splitext(n)[1].lower() in TEXT_EXT and "unsplash" in read(p).lower():
            errs.append(f"{os.path.relpath(p, proj)}: mentions unsplash")
    return errs


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage: demo-lint.py <project dir>")
    errs = lint(sys.argv[1].rstrip("/"))
    for e in errs:
        print("demo-lint:", e)
    print(f"demo-lint: {sys.argv[1]}: {'FAIL' if errs else 'ok'}")
    sys.exit(1 if errs else 0)


main()
