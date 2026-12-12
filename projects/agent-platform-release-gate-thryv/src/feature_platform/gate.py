"""CI entry point: python -m feature_platform.gate prompts/comment-theme/v2.json [--baseline prompts/comment-theme/v1.json]."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import PROMPTS, evaluate_prompt, gate


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="aprg-gate")
    ap.add_argument("candidate")
    ap.add_argument("--baseline", default=str(PROMPTS / "v1.json"))
    a = ap.parse_args(argv)
    cand = evaluate_prompt(json.loads(Path(a.candidate).read_text())["text"])
    base = evaluate_prompt(json.loads(Path(a.baseline).read_text())["text"]) if a.baseline != "none" else None
    checks = gate(cand, base)
    print(f"accuracy {cand['accuracy']:.2f} on {cand['n']} labelled comments; prompt {cand['prompt_tokens']} tokens")
    print("recall: " + " ".join(f"{t}={r:.2f}" for t, r in cand["recall"].items()))
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["name"] + ": " + c["detail"])
    return 0 if all(c["pass"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
