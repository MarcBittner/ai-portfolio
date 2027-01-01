"""Release check for an assistant that answers from a maintenance manual."""

import os
import sys

for name, value in {"MLFLOW_DISABLE_TELEMETRY": "true", "GIT_PYTHON_REFRESH": "quiet",
                    "MLFLOW_GENAI_EVAL_MAX_WORKERS": "1", "MLFLOW_GENAI_EVAL_SKIP_TRACE_VALIDATION": "true",
                    "MLFLOW_ENABLE_ASYNC_TRACE_LOGGING": "false", "MLFLOW_DISABLE_AGENT_HINT": "1",
                    "MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR": "false"}.items():
    os.environ.setdefault(name, value)

# MLflow's evaluation imports the Databricks SDK when it is installed. No workspace is used here,
# and the import costs about 55 MB of a 256 MB container.
sys.modules.setdefault("databricks.sdk", None)
