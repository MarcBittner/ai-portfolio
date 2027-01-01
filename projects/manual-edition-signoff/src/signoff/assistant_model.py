"""What MLflow logs as the model (models from code)."""

import mlflow
from mlflow.pyfunc import PythonModel

from signoff.assistant import Assistant
from signoff.questions import BY_ID


class PacklineAssistant(PythonModel):
    def load_context(self, context):
        config = dict(context.model_config)
        self.assistant = Assistant(config, config.pop("pages_path"))

    def predict(self, context, model_input, params=None):
        return self.assistant.run(BY_ID[model_input["question_id"]]["question"])


mlflow.models.set_model(PacklineAssistant())
