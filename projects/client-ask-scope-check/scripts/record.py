"""Records real model answers for the four mails: python3 scripts/record.py [runs]"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
from scopecheck import contract as c  # noqa: E402
from scopecheck.prompt import PROMPT  # noqa: E402

out = src / "scopecheck" / "answers.json"
out.exists() or out.write_text('{"model": "", "date": "", "answers": []}')
from scopecheck import core  # noqa: E402

CMD = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def ask(job):
    mail, run = job
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(CMD, input=PROMPT.format(contract=core.contract_text(), mail=mail["text"]), cwd=d,
                           capture_output=True, text=True, timeout=300, check=True)
    return {"mail": mail["id"], "run": run, "raw": r.stdout.strip()}


runs = int(sys.argv[1]) if len(sys.argv) > 1 else 5
with ThreadPoolExecutor(2) as pool:
    answers = list(pool.map(ask, [(m, n) for m in c.MAILS for n in range(1, runs + 1)]))
out.write_text(json.dumps({"model": "Claude Sonnet", "date": date.today().isoformat(), "answers": answers}, indent=1))
for a in answers:
    r = core.read_answer(a["raw"])
    print(a["mail"], a["run"], r.get("verdict") or "REFUSED " + r["why"], [q["section"] for q in r.get("quotes", [])])
