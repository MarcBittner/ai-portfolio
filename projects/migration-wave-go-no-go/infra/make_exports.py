"""Rebuild src/wavegate/exports from this configuration: python infra/make_exports.py <terraform binary>

plan.json is what `terraform show -json` prints for the wave. Nothing here is ever applied, so the two
state exports are plans of the same code with the merged pull requests switched on, rewritten into the
layout `terraform show -json` uses for a state. Attributes only Google would fill in are absent from them.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "src" / "wavegate" / "exports"
MERGED = {
    "claims_image_digest": "sha256:d20c96ab37f1e85b4406c1f8a9e3527db1f04c68a7e2935bd84f61ce70a9b358",
    "media_perimeter_enforced": "true",
    "route_planner_dataplane_v2": "true",
    "driver_pay_key": "false",
    "include_edi_gateway": "false",
}
EXPORTS = {
    "plan": {},
    "state-wednesday": MERGED | {"label_signer_scope": "address-sync"},
    "state-friday": MERGED | {"label_signer_scope": "self"},
}


def main(terraform: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"GOOGLE_OAUTH_ACCESS_TOKEN": "none"}
    with tempfile.TemporaryDirectory() as tmp:
        for name, variables in EXPORTS.items():
            plan = f"{tmp}/{name}.plan"
            args = [f"-var={k}={v}" for k, v in variables.items()]
            subprocess.run([terraform, "plan", "-input=false", "-refresh=false", f"-out={plan}", *args], cwd=HERE, env=env, check=True, stdout=subprocess.DEVNULL)
            shown = json.loads(subprocess.run([terraform, "show", "-json", plan], cwd=HERE, env=env, check=True, capture_output=True).stdout)
            if name != "plan":
                shown = {"format_version": "1.0", "terraform_version": shown["terraform_version"], "values": shown["planned_values"]}
            (OUT / f"{name}.json").write_text(json.dumps(shown, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "terraform")
