"""moto's AWS server plus two calls it lacks and the Terraform provider needs."""

import json
import sys

from moto.server import main
from moto.stepfunctions.responses import StepFunctionResponse


def validate(self):
    return 200, {}, json.dumps({"result": "OK", "diagnostics": [], "truncated": False})


def versions(self):
    return 200, {}, json.dumps({"stateMachineVersions": []})


StepFunctionResponse.validate_state_machine_definition = validate
StepFunctionResponse.list_state_machine_versions = versions
main(["-p", sys.argv[1]])
