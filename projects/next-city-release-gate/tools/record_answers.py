"""Ask a Claude model once for every prompt that any setting on the page can produce, and keep the replies.

Run from the project folder with DATABASE_URL set: python tools/record_answers.py
"""

import itertools
import json
import subprocess
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor

from citygate import cities as city_files
from citygate import db, release, writer

MODEL = "sonnet"
COMMAND = ["claude", "-p", "--model", MODEL, "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def every_setting(city):
    if city.live:
        yield city.settings
        return
    offered = city.offered_synonyms
    subsets = [list(c) for n in range(len(offered) + 1) for c in itertools.combinations(offered, n)]
    for cut, keep, synonyms, how, rerank in itertools.product(
        ["words40", "words80", "section"], [False, True], subsets, ["words", "meaning", "both"], [False, True]
    ):
        yield {"cut": cut, "keep_tables": keep, "synonyms": synonyms, "search": how, "rerank": rerank}


def collect() -> list[str]:
    cities = city_files.load_cities()
    prompts: dict[str, str] = {}

    def keep(text):
        prompts[writer.key(text)] = text

    writer.recorded = keep
    pool = db.pool(db.set_up(cities))
    for city in cities.values():
        for settings, shared in itertools.product(every_setting(city), [release.SHARED, release.SHARED_CHANGE]):
            space = uuid.uuid4().hex[:24]
            with pool.connection() as conn, conn.transaction(force_rollback=True):
                release.build(conn, space, 1, city, settings)
                release.score_city(conn, space, 1, city, settings, shared)
        print(city.name, len(prompts), "prompts so far")
    pool.close()
    return list(prompts.values())


def reply_to(text: str) -> str:
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(COMMAND, input=text, capture_output=True, text=True, timeout=180, cwd=empty, check=True)
    return done.stdout.strip()


def main() -> None:
    have = json.loads(writer.RECORDED.read_text()) if writer.RECORDED.exists() else {}
    prompts = collect()
    missing = [p for p in prompts if writer.key(p) not in have]
    print(f"{len(prompts)} prompts, {len(missing)} to ask")
    with ThreadPoolExecutor(max_workers=2) as workers:
        for text, reply in zip(missing, workers.map(reply_to, missing)):
            have[writer.key(text)] = {"model": f"claude {MODEL}", "prompt": text, "reply": reply}
    kept = {writer.key(p): have[writer.key(p)] for p in prompts}
    writer.RECORDED.write_text(json.dumps(dict(sorted(kept.items())), indent=1) + "\n")


if __name__ == "__main__":
    main()
