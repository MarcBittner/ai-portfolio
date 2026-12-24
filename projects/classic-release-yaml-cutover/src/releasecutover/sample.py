"""Invented release definition, trimmed from the shape a classic release export has. Task ids are written as names."""

MAIN_ONLY = {"name": "drop", "conditionType": "artifact", "value": {"sourceBranch": "main"}}


def _task(name, ref, **inputs):
    task, version = ref.split("@")
    return {"name": name, "task": task, "version": version, "inputs": inputs}


def _web_app(app):
    return _task(f"Deploy {app}", "AzureWebApp@1", azureSubscription="billing-azure", appName=app,
                 package="$(Pipeline.Workspace)/drop/api.zip")


def _after(stage):
    return {"name": stage, "conditionType": "environmentState"}


RELEASE = {
    "name": "Billing API release",
    "artifacts": [{"alias": "drop", "type": "Build"}],
    "triggers": [{"triggerType": "artifactSource", "artifactAlias": "drop",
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
            "workflowTasks": [
                _web_app("billing-api-qa"),
                _task("Publish test results", "PublishTestResults@2", testResultsFiles="**/smoke.xml"),
            ],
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
            "workflowTasks": [
                _web_app("billing-api-prod"),
                _task("Warm up", "PowerShell@2", targetType="inline",
                      script="Invoke-RestMethod https://billing-api-prod.example/health"),
            ],
        },
    ],
}
