from __future__ import annotations

LEVELS = ["beginner", "regular", "advanced", "power user"]
LEVEL_BY_STEPS = ["beginner", "beginner", "regular", "advanced", "power user"]

SURFACES = {
    "code": {
        "name": "Claude Code",
        "skills": [
            "Asks for changes in the terminal and reads the diff before accepting",
            "Keeps project rules in a CLAUDE.md the whole team shares",
            "Writes the failing test first and lets the assistant make it pass",
            "Runs sub-agents and hooks, and reviews every pull request with the assistant",
        ],
        "lab": "Lab 1: write the CLAUDE.md, then fix a bug test-first",
    },
    "work": {
        "name": "Claude for Work",
        "skills": [
            "Uses chat for drafting and summaries",
            "Uses shared projects with team documents as context",
            "Has written prompts that colleagues reuse",
            "Measures time saved on a named recurring task",
        ],
        "lab": "Lab 2: turn one weekly report into a shared project",
    },
    "cowork": {
        "name": "Cowork",
        "skills": [
            "Hands the assistant a folder of files and a clear outcome",
            "Reviews the plan before the assistant starts on files",
            "Sets what it may and may not touch",
            "Runs a repeatable task on a schedule and checks its output",
        ],
        "lab": "Lab 3: clean up a folder of invoices with a written boundary",
    },
    "platform": {
        "name": "Developer platform",
        "skills": [
            "Calls the API with a system prompt and structured output",
            "Gives the model tools and handles tool errors",
            "Has an evaluation set that runs before each prompt change",
            "Runs agents with MCP servers, audit logs and a human approval step",
        ],
        "lab": "Lab 4: build a tool-using agent with an eval gate",
    },
}


def assess(answers: dict[str, list[bool]]) -> dict:
    out = []
    for key, spec in SURFACES.items():
        have = answers.get(key, [])
        if len(have) != len(spec["skills"]):
            raise ValueError(f"{key}: expected {len(spec['skills'])} answers")
        run = 0
        for ok in have:
            if not ok:
                break
            run += 1
        gap = next((spec["skills"][i] for i, ok in enumerate(have) if not ok), None)
        out.append({
            "surface": key,
            "name": spec["name"],
            "level": LEVEL_BY_STEPS[run],
            "steps_done": run,
            "next_step": gap,
            "lab": spec["lab"] if gap else None,
            "skipped_ahead": [spec["skills"][i] for i, ok in enumerate(have) if ok and i >= run],
        })
    score = sum(o["steps_done"] for o in out)
    weakest = min(out, key=lambda o: o["steps_done"])
    return {
        "surfaces": out,
        "team_level": LEVEL_BY_STEPS[round(score / len(out))],
        "start_with": weakest["lab"] or "Every surface is at power-user level: move to the pattern review",
        "agenda": [o["lab"] for o in sorted(out, key=lambda o: o["steps_done"]) if o["lab"]],
    }
