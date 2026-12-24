"""Write the synthesized templates the app serves: the stack as it is, and with each single fix on."""

import json
from pathlib import Path

from telemetry_stack import synth

from stackgate.rules import FIXES

OUT = Path(__file__).resolve().parents[1] / "src" / "stackgate" / "templates"


def render(fixes: frozenset[str]) -> str:
    return json.dumps(synth(fixes), indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    (OUT / "base.json").write_text(render(frozenset()))
    for name in FIXES:
        (OUT / f"{name}.json").write_text(render(frozenset({name})))
