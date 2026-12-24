"""Invented release definition, trimmed from the shape a classic release export has.

An export holds ids for tasks and variable groups. They are written as names here.
"""

MAIN_ONLY = {"name": "billing-build", "conditionType": "artifact", "value": {"sourceBranch": "main"}}


def _task(name, ref, **inputs):
    task, version = ref.split("@")
    return {"name": name, "task": task, "version": version, "inputs": inputs}


def _web_app(app):
    return _task(f"Deploy {app}", "AzureWebApp@1", azureSubscription="billing-azure", appType="webAppLinux",
                 appName=app, package="$(System.DefaultWorkingDirectory)/billing-build/drop/api.zip")


def _call(name, app):
    return _task(name, "PowerShell@2", targetType="inline", script=f"Invoke-RestMethod https://{app}.example/health")


def _after(stage):
    return {"name": stage, "conditionType": "environmentState"}


RELEASE = {
    "name": "Billing API release",
    "artifacts": [{"alias": "billing-build", "type": "Build", "definition": "billing-api-build"}],
    "triggers": [{"triggerType": "artifactSource", "artifactAlias": "billing-build",
                  "triggerConditions": [{"sourceBranch": "main"}, {"sourceBranch": "feature/*"}]}],
    "variableGroups": ["billing-common"],
    "environments": [
        {
            "name": "Dev",
            "rank": 1,
            "variableGroups": [],
            "conditions": [{"name": "ReleaseStarted", "conditionType": "event"}],
            "executionPolicy": {"concurrencyCount": 0, "queueDepthCount": 0},
            "preDeployApprovals": {"approvals": [{"isAutomated": True}]},
            "preDeploymentGates": {"gates": []},
            "workflowTasks": [_web_app("billing-api-dev")],
        },
        {
            "name": "QA",
            "rank": 2,
            "variableGroups": ["billing-qa"],
            "conditions": [_after("Dev"), MAIN_ONLY],
            "executionPolicy": {"concurrencyCount": 1, "queueDepthCount": 0},
            "preDeployApprovals": {"approvals": [{"isAutomated": True}]},
            "preDeploymentGates": {"gates": []},
            "workflowTasks": [_web_app("billing-api-qa"), _call("Smoke test", "billing-api-qa")],
        },
        {
            "name": "Prod",
            "rank": 3,
            "variableGroups": ["billing-prod-secrets"],
            "conditions": [_after("QA"), MAIN_ONLY],
            "executionPolicy": {"concurrencyCount": 1, "queueDepthCount": 1},
            "preDeployApprovals": {
                "approvals": [{"isAutomated": False, "approver": {"displayName": "Release Managers"}}],
                "approvalOptions": {"releaseCreatorCanBeApprover": False, "timeoutInMinutes": 4320},
            },
            "preDeploymentGates": {"gates": [{"task": "AzureMonitor", "name": "No active production alerts"}]},
            "workflowTasks": [_web_app("billing-api-prod"), _call("Warm up", "billing-api-prod")],
        },
    ],
}
