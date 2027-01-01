import pytest

from heatcheck import stream
from heatcheck.fleet import STORY, Plan, fleet


@pytest.fixture(scope="session")
def story():
    return fleet(STORY, 7, never_report=23)


@pytest.fixture(scope="session")
def small(tmp_path_factory):
    """A small fleet through the real Spark job, once for a short and a long wait."""
    plans = {m: Plan(cars=70, rise_long=p.rise_long) for m, p in STORY.items()}
    readings, updates = fleet(plans, 11, never_report=3)
    root = tmp_path_factory.mktemp("stream")
    stream.write_messages(readings, root / "messages")
    spark = stream.session(root / "spark")
    runs = {h: stream.run(spark, root / "messages", root / f"wait{h}", h) for h in (1, 72)}
    spark.stop()
    return {"readings": readings, "updates": updates, "runs": runs, "root": root}
