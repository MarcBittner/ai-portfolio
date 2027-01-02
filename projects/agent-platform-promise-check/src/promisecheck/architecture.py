"""The page "Architecture" as Markdown, written from a test run: a promise that ran no test is not in it."""

import inspect
from pathlib import Path

REPO = "https://github.com/MarcBittner/ai-portfolio/blob/main/projects/agent-platform-promise-check"
ROOT = Path(__file__).parent

DRAWING = """```mermaid
flowchart LR
  people[Six people] --> desk[Service desk agent] & hr[People agent] & access[Access agent]
  desk & hr & access --> gateway[Gateway]
  gateway --> tools[Nine tools on one MCP server]
  gateway --> model[AI model]
```"""


def render(title, mode, difference, results):
    lines = ["# Architecture: three agents on one platform", "",
             "Made-up company, people and records. Nothing is connected to a real system.", "",
             f"Change checked: {title} ({'as the team asked' if mode == 'asked' else 'with the condition'}).", "",
             "```diff", difference or "no change to the settings", "```", "", DRAWING, "", "## Promises", ""]
    for r in results:
        if not r["run"].tried:
            continue
        path = Path(inspect.getsourcefile(r["test"]))
        line = inspect.getsourcelines(r["test"])[1]
        file = f"src/promisecheck/{path.relative_to(ROOT).as_posix()}"
        lines += [f"### {r['number']}. {r['words']}", "",
                  (f"- In this run: **{'holds' if r['holds'] else 'broken'}**, {r['run'].tried} tried, "
                   f"{len(r['run'].breaks)} broke it."),
                  f"- Test: [{file} line {line}]({REPO}/{file}#L{line}), `{r['test'].__name__}`", ""]
    return "\n".join(lines)
