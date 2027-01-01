"""Records one Claude answer for every draft the six shown firms can need. Keeps the prompt beside it."""

from __future__ import annotations

import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

from make_data import HERE
from nextstep import SETTINGS
from nextstep.desk import Desk
from nextstep.draft import RECORDED, check, key_of, prompt_for


def ask(prompt: str) -> str:
    with tempfile.TemporaryDirectory() as empty:
        return subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""],
            input=prompt, capture_output=True, text=True, timeout=200, check=True, cwd=empty).stdout.strip()


def main() -> None:
    desk = Desk()
    wanted = {}
    for name in desk.firm_names:
        for setting in SETTINGS:
            for new_entry in (False, True):
                p = desk.propose(name, setting, new_entry)
                wanted.setdefault(key_of(prompt_for(p)), (name, p))
    known = json.loads(RECORDED.read_text()) if RECORDED.exists() else {}
    todo = [k for k in wanted if k not in known]
    with ThreadPoolExecutor(2) as pool:
        for key, text in zip(todo, pool.map(lambda k: ask(prompt_for(wanted[k][1])), todo)):
            known[key] = text
    RECORDED.write_text(json.dumps({k: known[k] for k in wanted}, indent=1, ensure_ascii=False) + "\n")
    saved = HERE / "recorded"
    for key, (name, p) in wanted.items():
        (saved / f"draft_{key}.txt").write_text(prompt_for(p))
        print(name, p["setting"], p["step"], "refused:" if check(known[key], p) else "ok", check(known[key], p) or "")
    record_loose(desk, saved)


def record_loose(desk: Desk, saved) -> None:
    """The same facts, asked without the instruction to keep to them: what the check is there for."""
    target = RECORDED.with_name("loose_drafts.json")
    asked = [desk.propose(name, "proven") for name in desk.firm_names]
    asked += [desk.propose("Halvern Castings", "latest"), desk.propose("Tessary Foods", "salesforce")]
    known = {d["prompt"]: d["text"] for d in json.loads(target.read_text())} if target.exists() else {}
    prompts = [prompt_for(p, strict=False) for p in asked]
    with ThreadPoolExecutor(2) as pool:
        texts = list(pool.map(lambda x: known.get(x) or ask(x), prompts))
    out = [{"firm": p["firm"], "setting": p["setting"], "prompt": x, "text": t} for p, x, t in zip(asked, prompts, texts)]
    target.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for p, t in zip(asked, texts):
        print("loose", p["firm"], check(t, p))


if __name__ == "__main__":
    main()
