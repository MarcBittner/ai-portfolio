"""Records which files each committed plan was made from, so that they cannot drift apart."""

import hashlib
import json
import pathlib
import sys

CHANGES = pathlib.Path(__file__).resolve().parent.parent / "changes"
NAMES = ("first-draft", "closed-in-a-hurry", "closed-properly")


def digest(paths, base):
    h = hashlib.sha256()
    for path in sorted(paths):
        h.update(path.relative_to(base).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def current():
    out = {}
    for name in NAMES:
        base = CHANGES / name
        tf = [*base.glob("sign-in/*.tf"), *base.glob("sign-in/checks/*.hcl")]
        bicep = [*base.glob("platform/*.bicep"), *base.glob("platform/*.bicepparam")]
        out[name] = {
            "terraform_files": digest(tf, base),
            "terraform_plan": digest([base / "planned/terraform.json"], base),
            "bicep_files": digest(bicep, base),
            "bicep_snapshot": digest([base / "planned/bicep.json"], base),
        }
    return out


if __name__ == "__main__":
    if "--write" in sys.argv:
        (CHANGES / "hashes.json").write_text(json.dumps(current(), indent=1) + "\n")
