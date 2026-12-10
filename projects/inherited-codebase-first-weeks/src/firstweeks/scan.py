"""Reads a repository snapshot (path -> contents) and reports what is missing. Plain rules, no model."""
from __future__ import annotations

import re

DEPLOY_FILES = ("deploy.sh", "bin/deploy", "scripts/deploy", "Procfile", "Dockerfile", "config/deploy.rb")
CI_PREFIXES = (".github/workflows/", ".gitlab-ci", ".circleci/", "Jenkinsfile", "azure-pipelines")
TEST_RE = re.compile(r"(^|/)(spec|tests?)/|_(test|spec)\.[a-z]+$|Tests?\.cs$|\.(test|spec)\.[jt]sx?$")
SECRET_RE = re.compile(r"(password|passwd|db_pass|api_key|secret)\s*[:=]\s*['\"]?(?!ENV|\$\{|<%)[^\s'\"<;]{6,}", re.I)


def _find(files: dict[str, str], pred) -> list[str]:
    return sorted(p for p in files if pred(p))


def scan(files: dict[str, str], next_module: str = "") -> list[dict]:
    gaps = []

    def add(key: str, title: str, evidence: str) -> None:
        gaps.append({"id": key, "title": title, "evidence": evidence})

    leaked = _find(files, lambda p: bool(SECRET_RE.search(files[p])))
    if leaked:
        add("secrets", "Passwords are committed to the repository", "literal credential in " + ", ".join(leaked))
    deploys = _find(files, lambda p: p.startswith(DEPLOY_FILES) or ("deploy" in p.lower() and p.startswith(".github/")))
    if not deploys:
        manual = _find(files, lambda p: p.lower().startswith("readme") and bool(re.search(r"ssh|ftp|rdp|copy", files[p], re.I)))
        add("deploy", "There is no deploy anyone can run",
            f"no deploy script or pipeline; {manual[0]} describes manual steps" if manual else "no deploy script or pipeline")
    tests = _find(files, lambda p: bool(TEST_RE.search(p)))
    stem = next_module.rsplit("/", 1)[-1].split(".")[0].lower()
    if next_module and not any(stem in t.lower() for t in tests):
        add("tests", f"No test covers the code about to change ({next_module})",
            f"{len(tests)} test file(s) in the repository, none named for it")
    elif not tests:
        add("tests", "There are no tests", "no test files found")
    ci = _find(files, lambda p: p.startswith(CI_PREFIXES))
    if not ci:
        add("ci", "Nothing runs on a push", "no CI configuration")
    elif not any(re.search(r"\btest\b|rspec|phpunit|pytest", files[p], re.I) for p in ci):
        add("ci", "CI builds but runs no tests", ", ".join(ci) + " has no test step")
    if not _find(files, lambda p: "staging" in p.lower()):
        add("staging", "There is no staging environment", "no staging configuration")
    if not any(re.search(r"feature_?flag|flipper|launchdarkly|unleash", p + " " + c, re.I) for p, c in files.items()):
        add("flags", "Every change reaches every customer at once", "no feature flag library or switch")
    if not _find(files, lambda p: p.rsplit("/", 1)[-1] in ("CLAUDE.md", "AGENTS.md", ".cursorrules")):
        add("agents", "Coding agents have no instructions for this codebase", "no CLAUDE.md or AGENTS.md")
    return gaps
