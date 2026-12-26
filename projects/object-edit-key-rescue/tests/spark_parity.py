"""Runs the generated transform in a real local Spark and compares it with the app. Not part of pytest, because it needs
Java and pyspark: python tests/spark_parity.py"""
import csv
import io
import os
import runpy
import sys
import tempfile
import types
from pathlib import Path

from pyspark.sql import SparkSession

os.environ["PYSPARK_PYTHON"] = sys.executable
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from editrescue.main import PlanRequest, plan, sample

# The platform's own module only wires datasets to functions, so stand-ins are enough to run the function itself.
api = types.ModuleType("transforms.api")
api.Input = api.Output = api.Check = lambda *a, **k: None
api.transform_df = lambda *a, **k: (lambda f: f)
root = types.ModuleType("transforms")
root.expectations = types.SimpleNamespace(primary_key=lambda *a: None)
sys.modules |= {"transforms": root, "transforms.api": api}

KEY = ["company", "po_number", "po_line"]
s = sample("number")
p = plan(PlanRequest(**s, columns=KEY, wins={"promised_date": "column", "priority": "column"}))
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "transform.py"
    file.write_text(p["files"]["transform.py"])
    module = runpy.run_path(str(file))

spark = SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false").config(
    "spark.sql.shuffle.partitions", "2").getOrCreate()
rows = list(csv.DictReader(io.StringIO(s["builds"])))
rows.append(dict(rows[-1], company=" a|b", po_number="007", po_line="x\\y"))
last = rows[-1]["build"]
out = module["compute"](spark.createDataFrame([r for r in rows if r["build"] == last]).drop("build"), spark.createDataFrame(rows)).collect()

from editrescue.keys import key_of

want = {key_of(r, KEY) for r in rows if r["build"] == last}
assert {r["line_key"] for r in out} == want and len(out) == len(want), "keys differ"
assert r"A\|B|7|X\Y".replace("X\\Y", "X\\\\Y") in want
applied = {(a["key"], a["property"]) for a in p["apply"]}
by_key = {r["line_key"]: r for r in out}
checked = 0
for e in p["edits"]:
    if e["property"] in ("promised_date", "priority") and e["fate"] in ("move", "source", "caught_up"):
        r = by_key[e["made_on"]["id"].replace(" / ", "|")]
        newer = (r[e["property"] + "_changed_at"] or "") > e["edited_at"]
        assert newer == (e["fate"] != "move"), e
        checked += 1
blank = module["with_key"](spark.createDataFrame([dict(rows[0], company=" ")])).collect()[0]
assert blank["line_key"] is None
print(f"same {len(want)} keys, {checked} edits judged alike, a blank part gives no key")
