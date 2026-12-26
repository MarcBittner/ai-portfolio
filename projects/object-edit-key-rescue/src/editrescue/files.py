"""The two files that carry the plan into the platform: a PySpark transform and the list of edits to apply again."""
import csv
import io
import json

HEADER = '''"""Builds the dataset behind the object type, with a key that names the same line in each build.

lines    the cleaned source lines of this build
archive  the lines of the earlier builds and of this one, with the time of each build in "build"
Set the three dataset paths before the first run.
"""
from functools import reduce

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F
from transforms import expectations as E
from transforms.api import Check, Input, Output, transform_df

'''
BODY = '''

def clean(column: str):
    """Spaces, letter case and leading zeros must not make a new line."""
    text = F.upper(F.trim(F.col(column).cast("string")))
    return F.when(text.rlike("^[0-9]+$"), F.regexp_replace(text, "^0+(?=[0-9])", "")).otherwise(text)


def with_key(df: DataFrame) -> DataFrame:
    """A blank part gives no key at all, and the check below then fails the build."""
    parts = [F.regexp_replace(clean(c), r"([\\\\|])", r"\\\\$1") for c in KEY_PARTS]
    whole = reduce(lambda a, b: a & b, [F.length(p) > 0 for p in parts])
    return df.withColumn(KEY, F.when(whole, F.concat_ws("|", *parts)))


def own_change_time(archive: DataFrame, column: str) -> DataFrame:
    """When this column of a line last changed, or else the first build that has the line.
    The row's own change time also moves when another column changes."""
    order = Window.partitionBy(KEY).orderBy("build")
    now = F.coalesce(clean(column), F.lit(""))
    before = F.lag(now).over(order)
    marked = with_key(archive).withColumn("_changed", F.when(before.isNotNull() & (before != now), F.col("build")))
    return marked.groupBy(KEY).agg(F.coalesce(F.max("_changed"), F.min("build")).alias(column + "_changed_at"))


@transform_df(
    Output("/set/the/output/path", checks=Check(E.primary_key(KEY), "one line, one key", on_error="FAIL")),
    lines=Input("/set/the/lines/path"),
    archive=Input("/set/the/archive/path"),
)
def compute(lines: DataFrame, archive: DataFrame) -> DataFrame:
    out = with_key(lines.drop(KEY))
    for column in OWN_CHANGE_TIME:
        out = out.join(own_change_time(archive.drop(KEY), column), KEY, "left")
    return out
'''


def transform(old_key: str, key: list[str], own_time: list[str]) -> str:
    text = lambda v: json.dumps(v)
    return (f"{HEADER}KEY = {text(old_key)}\nKEY_PARTS = {text(key)}\n"
            f"# Properties where the newer value wins, judged by the column's own change time.\nOWN_CHANGE_TIME = {text(own_time)}\n{BODY}")


def edits_csv(apply: list[dict]) -> str:
    f = io.StringIO()
    w = csv.DictWriter(f, ["key", "property", "value", "edited_at", "edited_by", "edit_id"], lineterminator="\n")
    w.writeheader()
    w.writerows(apply)
    return f.getvalue()
