import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("airflow")
DAG_FILE = Path(__file__).resolve().parents[1] / "dags" / "drug_cost_dag.py"


def test_dag_order_and_run(tmp_path, monkeypatch):
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "w.duckdb"))
    spec = importlib.util.spec_from_file_location("drug_cost_dag", DAG_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    dag = module.drug_cost_marts()
    order = [t.task_id for t in dag.topological_sort()]
    from drugcost import pipeline

    assert order == pipeline.TASKS
    with pipeline.duckdb.connect(str(tmp_path / "w.duckdb")) as con:
        pipeline.land_files(con)
        pipeline.clean_drug_file(con)
    with pytest.raises(ValueError, match="not publishing"):
        dag.get_task("check_clean_prices").python_callable()
