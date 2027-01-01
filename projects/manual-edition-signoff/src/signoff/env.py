"""Settings MLflow reads when it is imported, so this is imported first."""

import ctypes
import gc
import os
import sys

from sqlalchemy import event
from sqlalchemy.engine import Engine

for name, value in {
    "MLFLOW_ENABLE_ASYNC_TRACE_LOGGING": "false",
    "MLFLOW_DISABLE_TELEMETRY": "true",
    "DO_NOT_TRACK": "true",
    # Threads only pay off when a live model is being waited for; each one costs memory.
    "MLFLOW_GENAI_EVAL_MAX_WORKERS": "4" if os.environ.get("LLM_GATEWAY_URL") else "1",
    "MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS": "1",
    # MLflow keeps finished traces in memory as well as in the store.
    "MLFLOW_TRACE_BUFFER_MAX_SIZE": "30",
    "MLFLOW_TRACE_BUFFER_TTL_SECONDS": "60",
    "TOKIO_WORKER_THREADS": "1",
    "MLFLOW_GENAI_EVAL_SKIP_TRACE_VALIDATION": "true",
    "MLFLOW_DISABLE_AGENT_HINT": "1",
    "MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR": "false",
    "MLFLOW_LOGGING_LEVEL": "WARNING",
    "GIT_PYTHON_REFRESH": "quiet",
    "OPENBLAS_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
    "TQDM_DISABLE": "1",
}.items():
    os.environ.setdefault(name, value)


@event.listens_for(Engine, "connect")
def _no_fsync(connection, _record):
    # The store is rebuilt from the image's seed; waiting for the disk made a build take twice as long.
    connection.execute("PRAGMA synchronous=OFF")


def give_back_memory():
    """Returns freed pages to the system, so the container stays within its limit."""
    gc.collect()
    try:
        ctypes.CDLL(None).malloc_trim(0)
    except (OSError, AttributeError):
        pass


# mlflow.genai.evaluate imports the Databricks SDK up front, about 40 MB, even with a local store.
# There is no workspace here, and MLflow carries on when the import fails.
sys.modules.setdefault("databricks.sdk", None)
