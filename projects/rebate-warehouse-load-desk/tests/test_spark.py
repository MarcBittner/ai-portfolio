import json

import pytest

from rebatedw import pipeline, sources

pytest.importorskip("pyspark")


def test_spark_ods_equals_sql_ods(tmp_path):
    from ods_job import read_events, to_ods
    from pyspark.sql import SparkSession

    path = tmp_path / "landing.jsonl"
    events = [dict(e, payload={k: None if v is None else str(v) for k, v in e["payload"].items()})
              for e in sources.events()]
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    spark = SparkSession.builder.master("local[1]").config("spark.ui.enabled", "false").getOrCreate()
    try:
        got = {(r.system, r.entity, r.key, r.seq) for r in to_ods(read_events(spark, str(path))).collect()}
    finally:
        spark.stop()
    want = set(pipeline.build(4).execute("SELECT system, entity, key, seq FROM ods").fetchall())
    assert got == want
