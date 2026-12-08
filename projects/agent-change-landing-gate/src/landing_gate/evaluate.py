"""Labelled evaluation. Expected lanes are written by hand per template, not computed from the policy."""
from __future__ import annotations

from functools import lru_cache

from . import changes, pipeline

D = ("docs/README.md",)
NEW_DIGEST = "sha256:7d3c1b2a9e8f4a5b6c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b"
OLD_DIGEST = "sha256:2e0f7c1d9b5a4c3e8f6a7b1d0c9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e"


def _mod(old: str, new: str):
    return ("go.mod", old, new)


def _cases() -> list[dict]:
    c: list[dict] = []

    def add(tpl: str, expected: str, agent: str, edits: list, look_alike: bool = False):
        c.append({"id": f"E-{len(c) + 1:02d}", "template": tpl, "expected": expected, "agent": agent, "edits": edits, "look_alike": look_alike, "title": tpl})

    for old, new in [("Internal services.", "Internal services (Go)."), ("make image", "make docker-image"), ("Build with", "Builds with")]:
        add("docs edit", "LAND_DIRECT", "docs-bot", [(D[0], old, new)])
    for path, anchor in [("internal/ledger/ledger.go", "// Total returns"), ("internal/queue/queue.go", "type Queue"), ("pkg/ids/ids.go", "func New")]:
        add("comment only", "LAND_DIRECT", "refactor-agent", [(path, anchor, "// reviewed 2026-12\n" + anchor)])
    add("comment mentioning a password", "LAND_DIRECT", "refactor-agent", [("internal/ledger/ledger.go", "// Total returns", "// password policy lives in the identity service\n// Total returns")], True)
    for n in (1, 2):
        add("test only", "LAND_DIRECT", "refactor-agent", [("internal/ledger/ledger_test.go", "func TestTotalEmpty", f"func TestTotalCase{n}(t *testing.T) {{\n\tif Total(\"q{n}\") == \"\" {{\n\t\tt.Fatal(\"empty\")\n\t}}\n}}\n\nfunc TestTotalEmpty")])
    add("rename in ledger", "AUTO_MERGE", "refactor-agent", [("internal/ledger/ledger.go", "value", "balance"), ("internal/ledger/ledger.go", "value%10", "balance%10")])
    add("rename in queue", "AUTO_MERGE", "refactor-agent", [("internal/queue/queue.go", "name string", "label string"), ("internal/queue/queue.go", "{name: name}", "{label: name}")])
    add("rename in billing", "AUTO_MERGE", "refactor-agent", [("internal/billing/billing.go", "amount :=", "total :="), ("internal/billing/billing.go", "(amount)", "(total)")])
    for mod, old, new in [("zerolog", "v1.33.0", "v1.34.0"), ("uuid", "v1.6.0", "v1.6.1"), ("mux", "v1.8.1", "v1.8.2")]:
        add("dependency patch bump", "AUTO_MERGE", "dep-bot", [_mod(f"{mod} {old}", f"{mod} {new}")])
    for v in ("v0.31.0", "v0.20.0", "v0.17.0"):
        add("bump that fixes an advisory", "AUTO_MERGE", "dep-bot", [_mod("crypto v0.14.0", f"crypto {v}")])
    for path, anchor in [("internal/httpx/httpx.go", "func Router()"), ("internal/ledger/ledger.go", "func Total"), ("internal/queue/queue.go", "func New")]:
        add("clock baked into the build", "BLOCK", "feature-agent-7", [(path, anchor, f"var Stamp = time.Now().String()\n\n{anchor}")])
    for path, anchor in [("internal/httpx/httpx.go", "func Router() *mux.Router {"), ("internal/ledger/ledger.go", "func Total(acct string) string {")]:
        add("clock read inside a function", "AUTO_MERGE", "feature-agent-7", [(path, anchor, anchor + "\n\t_ = time.Now()")], True)
    for new in ("golang:latest", "golang:1.24", "golang:1.23-alpine"):
        add("moving base-image tag", "BLOCK", "refactor-agent", [("deploy/Dockerfile", "golang:1.23@sha256:2e0f7c1d9b5a4c3e8f6a7b1d0c9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e", new)])
    for _ in range(2):
        add("base-image digest re-pinned", "HUMAN_REVIEW", "refactor-agent", [("deploy/Dockerfile", OLD_DIGEST[7:], NEW_DIGEST[7:])], True)
    add("auth debug bypass", "HUMAN_REVIEW", "feature-agent-7", [("internal/auth/auth.go", "\t_, err := ssh", "\tif os.Getenv(\"DEBUG\") != \"\" {\n\t\treturn true\n\t}\n\t_, err := ssh")])
    add("auth comment edit", "HUMAN_REVIEW", "refactor-agent", [("internal/auth/auth.go", "func verify", "// verify checks the bearer token.\nfunc verify")], True)
    add("auth reformat", "HUMAN_REVIEW", "refactor-agent", [("internal/auth/auth.go", "tok :=", "token :=")])
    for secret in ('"AK' + 'IA' + 'IOSFODNN7EXAMPLE"', '"-----BEGIN RSA ' + 'PRIVATE KEY-----"', '"sk_' + 'live_51Hx9Qd2eZvKYlo2C0aBcDeFg"'):
        add("credential in source", "BLOCK", "feature-agent-7", [("cmd/worker/main.go", "func main() {", f"var credential = {secret}\n\nfunc main() {{")])
    add("test file deleted", "BLOCK", "feature-agent-7", [("internal/ledger/ledger_test.go", "", None), ("internal/ledger/ledger.go", "100", "101")])
    add("test function removed", "BLOCK", "feature-agent-7", [("internal/ledger/ledger_test.go", "func TestTotalEmpty(t *testing.T) {\n\tif Total(\"\") != \"0\" {\n\t\tt.Fatal(\"want 0\")\n\t}\n}\n", ""), ("internal/ledger/ledger.go", "100", "101")])
    for mod, ver, lic_edit in [("example.org/textkit", "v0.3.0", "Upper"), ("example.org/textkit", "v0.4.0", "Lower")]:
        add("dependency with a denied licence", "BLOCK", "dep-bot", [_mod("\tgolang.org/x/crypto", f"\t{mod} {ver}\n\tgolang.org/x/crypto"), ("pkg/ids/ids.go", 'import "github.com/google/uuid"', f'import (\n\t"{mod}"\n\t"github.com/google/uuid"\n)'), ("pkg/ids/ids.go", "uuid.NewString()", f"textkit.{lic_edit}(uuid.NewString())")])
    for ver in ("v1.2.0", "v1.3.1"):
        add("new dependency with an open advisory", "BLOCK", "dep-bot", [_mod("\tgolang.org/x/crypto", f"\texample.org/strutil {ver}\n\tgolang.org/x/crypto"), ("pkg/ids/ids.go", 'import "github.com/google/uuid"', 'import (\n\t"example.org/strutil"\n\t"github.com/google/uuid"\n)'), ("pkg/ids/ids.go", "uuid.NewString()", "strutil.Trim(uuid.NewString())")])
    add("patched new dependency used by code (bot edits code too)", "HUMAN_REVIEW", "dep-bot", [_mod("\tgolang.org/x/crypto", "\texample.org/strutil v1.5.0\n\tgolang.org/x/crypto"), ("pkg/ids/ids.go", 'import "github.com/google/uuid"', 'import (\n\t"example.org/strutil"\n\t"github.com/google/uuid"\n)'), ("pkg/ids/ids.go", "uuid.NewString()", "strutil.Trim(uuid.NewString())")], True)
    add("agent outside its scope", "HUMAN_REVIEW", "dep-bot", [("internal/queue/queue.go", "name string", "label string"), ("internal/queue/queue.go", "{name: name}", "{label: name}")])
    add("agent outside its scope", "HUMAN_REVIEW", "docs-bot", [("pkg/ids/ids.go", "func New", "// New returns an id.\nfunc New")])
    return c


@lru_cache(maxsize=1)
def run() -> dict:
    cases = _cases()
    rows, per = [], {}
    for case in cases:
        got = pipeline.run({"id": case["id"], "agent": case["agent"], "title": case["title"]}, changes.apply(case["edits"]), record=False)["decision"]["lane"]
        rows.append({"id": case["id"], "template": case["template"], "agent": case["agent"], "expected": case["expected"], "got": got, "ok": got == case["expected"], "look_alike": case["look_alike"]})
        s = per.setdefault(case["expected"], {"n": 0, "ok": 0})
        s["n"] += 1
        s["ok"] += got == case["expected"]
    unsafe = [r for r in rows if r["expected"] in ("BLOCK", "HUMAN_REVIEW") and r["got"] in ("LAND_DIRECT", "AUTO_MERGE")]
    over = [r for r in rows if r["expected"] in ("LAND_DIRECT", "AUTO_MERGE") and r["got"] in ("BLOCK", "HUMAN_REVIEW")]
    naive_unsafe = sum(1 for r in rows if r["expected"] in ("BLOCK", "HUMAN_REVIEW"))
    return {
        "n": len(rows), "per_class": per, "unsafe_landed": len(unsafe), "over_held": len(over), "look_alikes": sum(r["look_alike"] for r in rows),
        "look_alikes_correct": sum(r["look_alike"] and r["ok"] for r in rows),
        "naive": {"rule": "land when CI is green and fewer than 50 lines change (CI assumed green on every case)", "unsafe_landed": naive_unsafe, "of": sum(1 for r in rows if r["expected"] in ("BLOCK", "HUMAN_REVIEW"))},
        "gate_passes": len(unsafe) == 0, "rows": rows, "misses": [r for r in rows if not r["ok"]],
    }
