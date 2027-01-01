"""Records the agents' answers once, one `claude -p` call per agent, alert and version of the lines.

Each call is a fresh process with no tools, no settings and its system prompt replaced, so a reader gets
only its own part, never two versions of one alert, and is told nothing about false lines or the truth.
Run from the project folder: python tools/record.py. Rows already recorded are kept.
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from witnesscheck import agents, faults
from witnesscheck.lines import DATA, load_alerts, load_truth, numbered
from witnesscheck.models import Finding

ANSWERS = DATA / "answers.jsonl"
COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--output-format", "json"]


def ask(job):
    who, alert_id, variant, text, given = job
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run([*COMMAND, "--system-prompt", agents.SYSTEM[who]], input=text, cwd=empty,
                              capture_output=True, text=True, timeout=240, check=False)
    reply = json.loads(done.stdout)
    if reply.get("is_error"):
        raise RuntimeError(f"{who} {alert_id} {variant}: {reply.get('result')}")
    used = reply["usage"]
    row = {"who": who, "alert": alert_id, "variant": variant, "findings": None, "prompt": text,
           "reply": reply["result"], "model": ",".join(reply["modelUsage"]),
           "usage": {"tokens_in": used["input_tokens"] + used["cache_creation_input_tokens"]
                     + used["cache_read_input_tokens"], "tokens_out": used["output_tokens"],
                     "usd": reply["total_cost_usd"], "seconds": round(reply["duration_ms"] / 1000, 1)}}
    try:
        row["findings"] = [f.model_dump() for f in agents.parse(who, reply["result"], given).values()]
    except (ValueError, KeyError, TypeError) as bad:
        row["error"] = str(bad)[:300]  # it stays in and is counted
    return row


def jobs(done):
    alerts, truth = load_alerts(), load_truth()
    for alert_id, alert in alerts.items():
        for who in ("signins", "programs", "single"):
            versions = ["base"] + ([f"false-{a}" for a in ("signins", "programs", "connections")]
                                   if who == "single" else ["false"])
            for v in versions:
                if (who, alert_id, v) in done:
                    continue
                false_in = v.removeprefix("false-") if v.startswith("false-") else (who if v == "false" else None)
                yield who, alert_id, v, agents.prompt(who, alert, numbered(alert, false_in)), None
        # connections is handed a programs finding, so it is recorded after programs
        if ("programs", alert_id, "base") not in done or ("programs", alert_id, "false") not in done:
            continue
        for fault in ("none", "false-connections", "false-programs", "silent-programs", "wrong-programs"):
            v = faults.variant("connections", fault)
            if ("connections", alert_id, v) in done:
                continue
            logs = numbered(alert, faults.false_log(fault))
            source = done[("programs", alert_id, faults.variant("programs", fault))]["findings"]
            given = Finding(**source[0]) if source else None
            if fault == "silent-programs":
                given = None
            if fault == "wrong-programs":
                given = faults.wrong_programs(alert, truth[alert_id]["verdict"], done)
            yield ("connections", alert_id, v, agents.prompt("connections", alert, logs, given),
                   [given.agent] if given else [])


def main():
    done = faults.load_answers(ANSWERS) if ANSWERS.exists() else {}
    for phase in (1, 2):
        todo = list(jobs(done))
        print(f"phase {phase}: {len(todo)} calls", flush=True)
        with ThreadPoolExecutor(4) as pool, ANSWERS.open("a") as out:
            for row in pool.map(ask, todo):
                out.write(json.dumps(row) + "\n")
                out.flush()
                done[(row["who"], row["alert"], row["variant"])] = row
    print(len(done), "rows;", sum(r["findings"] is None for r in done.values()), "unusable")
    (DATA / "prompts.json").write_text(json.dumps(agents.SYSTEM, indent=1) + "\n")


if __name__ == "__main__":
    main()
