"""Tunes every version and looks at the last weeks BEFORE the cut, kind by kind. The test weeks stay closed.

    python -m scripts.preview
"""

import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

from market.make_market import Market, to_db
from training import data as sales
from training import model as models

SEED = 2027


def main():
    con = to_db(Market(SEED).sales(SEED + 1))
    start = sales.CUT - dt.timedelta(28)
    weeks = sales.read(con, start, sales.CUT)
    tuned, misses = {}, {}
    for version in ["present", "c1", "c2", "c3"]:
        params, score = models.tune(con, version)
        tuned[version] = params
        model = models.fit(models.training_set(con, version, start), version, params)
        misses[version] = models.miss(model.predict(weeks), weeks["price"])
        print(version, params, round(score, 3), flush=True)
    for kind in ["all"] + sorted(set(weeks["kind"].tolist())):
        rows = (weeks["kind"] == kind) if kind != "all" else slice(None)
        print(f"{kind:14}", " ".join(f"{v}={misses[v][rows].mean():.2f}" for v in misses))
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / "tuned.json")
    out.write_text(json.dumps(tuned))


if __name__ == "__main__":
    main()
