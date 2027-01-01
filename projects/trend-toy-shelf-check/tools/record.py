"""Asks a Claude model once, while building, and saves the prompts and its answers.

Needs the `claude` command. Run from the project folder: python tools/record.py
"""

import json
import subprocess
import sys
import tempfile

from trendshelf import model, pipeline

OUT = pipeline.DATA / "model"


def claude(prompt):
    # An empty folder, so that nothing but the prompt reaches the model.
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "",
             "--strict-mcp-config", "--tools", ""],
            input=prompt, capture_output=True, text=True, timeout=280, cwd=empty, check=True)
    return done.stdout


def save(name, prompt):
    (OUT / f"{name}_prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    answer = model.parse(claude(prompt))
    assert answer, name
    (OUT / f"{name}_answer.json").write_text(
        json.dumps(answer, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    trends = pipeline.read_trends()
    posts = pipeline.read_posts()
    if "cards" not in sys.argv:
        save("placement", model.placement_prompt(trends, pipeline.untagged(trends, posts)))
    samples = pipeline.samples(trends, posts, pipeline.placements(trends, posts))
    save("cards", model.card_prompt(trends, samples))


if __name__ == "__main__":
    main()
