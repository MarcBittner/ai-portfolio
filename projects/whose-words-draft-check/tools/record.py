"""Makes the recorded answers with `claude -p`: python tools/record.py ep1 [ep2]. Needs no key in the repository."""

import datetime
import json
import subprocess
import sys
import tempfile

from ninedrafts import check, records, show

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--output-format", "json"]


def ask(prompt, extra):
    path = records.ANSWERS / f"{records.key(prompt)}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    for _ in range(2):
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, timeout=280, cwd=empty,
                                  check=True)
        reply = json.loads(done.stdout)
        text = reply["result"]
        try:
            answer = json.loads(text[text.index("{"): text.rindex("}") + 1])
            break
        except ValueError:
            print("not JSON, asked again")
    model = max(reply["modelUsage"], key=lambda m: reply["modelUsage"][m]["outputTokens"])
    record = {"model": model, "day": datetime.date.today().isoformat(), **extra, "prompt": prompt, "answer": answer}
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    records.recorded.cache_clear()
    return record


def sentences(episode):
    found = [row["text"] for row in show.read_json(f"sentences{episode[2:]}.json")]
    if episode == "ep1":
        found += [s["text"] for d in show.read_json("drafts.json") for s in d["sentences"]]
    return sorted({t for t in found if not check.QUOTED.search(t)}, key=records.key)


def judge(loaded, listed, variant):
    prompt = records.judge_prompt(loaded, listed)
    record = ask(prompt, {"kind": "judge", "episode": loaded.episode, "variant": variant})
    if "judged" not in record:
        record["judged"] = []
        for entry in record["answer"]["judged"]:
            cited = {str(i): records.line_print(loaded.line(i)) for i in entry["lines"] if 1 <= i <= len(loaded.lines)}
            record["judged"].append({"sentence": listed[entry["n"] - 1], "variant": variant, "cited": cited,
                                     "verdict": entry["verdict"], "words": entry["words"], "why": entry["why"]})
        path = records.ANSWERS / f"{records.key(prompt)}.json"
        path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        records.judgements.cache_clear()


def main(episode):
    records.ANSWERS.mkdir(exist_ok=True)
    base = show.bare(episode)
    ask(records.reading_prompt(base), {"kind": "reading", "episode": episode, "variant": "A"})
    listed = sentences(episode)
    judge(show.load(episode), listed, "A")
    if episode != "ep1":
        return
    for choice in show.choices()[1:]:
        patched = show.bare(episode, choice["patch"])
        patched.variant = choice["id"]
        first, last, at = records.window(show.bare(episode), choice["patch"])
        ask(records.reading_prompt(patched, first, last),
            {"kind": "reading", "episode": episode, "variant": choice["id"]})
        touched = [t for t in listed if (e := records.judgement(show.load(episode), t)) and str(at) in e["cited"]]
        if touched:
            judge(patched, touched, choice["id"])


if __name__ == "__main__":
    for name in sys.argv[1:]:
        main(name)
