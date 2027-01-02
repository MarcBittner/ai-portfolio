"""python -m draftmorning.build: work out the three choices ahead of time."""

import json

from .morning import DATA, build

if __name__ == "__main__":
    (DATA / "precomputed.json").write_text(json.dumps(build(), indent=1))
