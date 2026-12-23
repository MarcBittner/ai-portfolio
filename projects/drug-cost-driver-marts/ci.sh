# ci-tools: java
# Airflow pins its own dependency set, so the DAG test gets a separate environment.
ci_default
rm -rf "$scratch/af"
python3 -m venv "$scratch/af"
"$scratch/af/bin/pip" install -q --disable-pip-version-check "apache-airflow==3.1.3" duckdb pytest \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.1.3/constraints-$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")').txt"
AIRFLOW_HOME="$scratch/airflow" PYTHONPATH=src "$scratch/af/bin/python" -m pytest -q tests/test_dag.py
