"""Writes the YAML pipeline for a classic release, and lists the settings that cannot live in the file."""

import yaml

MAIN = "and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))"
DEFAULT_APPROVAL_TIMEOUT = 43200  # minutes: an Azure Pipelines approval waits 30 days unless told otherwise


def environment_name(stage):
    return f"billing-{stage.lower()}"


def approval_of(env):
    manual = [a for a in env["preDeployApprovals"]["approvals"] if not a["isAutomated"]]
    if not manual:
        return None
    options = env["preDeployApprovals"].get("approvalOptions", {})
    return {
        "approvers": [a["approver"]["displayName"] for a in manual],
        "allowSelfApproval": options.get("releaseCreatorCanBeApprover", True),
        "timeoutMinutes": options.get("timeoutInMinutes", DEFAULT_APPROVAL_TIMEOUT),
    }


def yaml_inputs(task):
    """A classic release and a deployment job unpack the build in different folders, under the same alias."""
    return {k: v.replace("$(System.DefaultWorkingDirectory)", "$(Pipeline.Workspace)") for k, v in task["inputs"].items()}


def limited(env):
    return env["executionPolicy"]["concurrencyCount"] > 0


def to_yaml(release, controls):
    """controls=False carries over the tasks only, which is where a first conversion usually stops."""
    branches = [c["sourceBranch"] for c in release["triggers"][0]["triggerConditions"]]
    groups = list(release["variableGroups"])
    if not controls:
        groups += [g for env in release["environments"] for g in env["variableGroups"]]
    stages = []
    for env in release["environments"]:
        stage = {"stage": env["name"]}
        after = [c["name"] for c in env["conditions"] if c["conditionType"] == "environmentState"]
        if after:
            stage["dependsOn"] = after[0]
        if controls:
            if any(c["conditionType"] == "artifact" for c in env["conditions"]):
                stage["condition"] = MAIN
            if limited(env):
                stage["lockBehavior"] = "runLatest" if env["executionPolicy"]["queueDepthCount"] == 1 else "sequential"
            if env["variableGroups"]:
                stage["variables"] = [{"group": g} for g in env["variableGroups"]]
        steps = [
            {"task": f"{t['task']}@{t['version']}", "displayName": t["name"], "inputs": yaml_inputs(t)}
            for t in env["workflowTasks"]
        ]
        stage["jobs"] = [{
            "deployment": f"Deploy{env['name']}",
            "environment": environment_name(env["name"]),
            "strategy": {"runOnce": {"deploy": {"steps": steps}}},
        }]
        stages.append(stage)
    build = release["artifacts"][0]
    document = {"trigger": "none",  # a finished build starts the release, not a push
                "resources": {"pipelines": [{"pipeline": build["alias"], "source": build["definition"],
                                             "trigger": {"branches": {"include": branches}}}]},
                "variables": [{"group": g} for g in groups],
                "stages": stages}
    return yaml.safe_dump(document, sort_keys=False, width=120)


def environment_checks(release):
    """What has to be set on each Azure DevOps environment: none of it can be written in the pipeline file."""
    checks = {}
    for env in release["environments"]:
        checks[environment_name(env["name"])] = {
            "approval": approval_of(env),
            "alertGate": bool(env["preDeploymentGates"]["gates"]),
            "exclusiveLock": limited(env),
        }
    return checks
