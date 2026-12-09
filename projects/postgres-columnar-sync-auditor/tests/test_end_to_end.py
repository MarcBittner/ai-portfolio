import os
import tempfile
from pathlib import Path

import pytest

from colsync.evaluate import evaluate
from colsync.pg import Cluster, bindir

pytestmark = pytest.mark.skipif(bindir() is None or os.geteuid() == 0,
                                reason="needs Postgres server binaries and a non-root user")


def test_gate_against_a_real_postgres():
    with tempfile.TemporaryDirectory(prefix="cs") as tmp:  # short path for the unix socket
        cluster = Cluster(Path(tmp))
        cluster.start()
        try:
            result = evaluate(cluster, Path(tmp) / "wh")
        finally:
            cluster.stop()
    assert result["passed"], result["rows"]
    assert result["missed_by_counts"] == 2
