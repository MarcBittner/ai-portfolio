"""Small hand-made plans, so each rule can be worked out on paper."""

import json

LAMBDA = "arn:aws:lambda:eu-west-1:1:function:"
ANY = [{"Effect": "Allow", "Action": "*", "Resource": "*"}]


def change(kind, before, after, unknown=None, actions=None):
    if actions is None:
        actions = ["create"] if before is None else ["delete"] if after is None else ["update"]
        if before == after:
            actions = ["no-op"]
    return {
        "address": f"{kind}.x",
        "type": kind,
        "mode": "managed",
        "change": {"actions": actions, "before": before, "after": after, "after_unknown": unknown or {}},
    }


def fn(name, old, new, actions=None):
    def side(tag, version):
        return tag and {
            "function_name": name,
            "arn": LAMBDA + name,
            "image_uri": f"repo/{name}:{tag}",
            "publish": True,
            "version": version,
        }

    if old == new:
        return change("aws_lambda_function", side(old, "7"), side(new, "7"))
    after = side(new, None)
    return change("aws_lambda_function", side(old, "7"), after, {"version": True}, actions)


def alias(name, moves=True, label="live"):
    before = {"name": label, "function_name": name, "function_version": "7"}
    after = {"name": label, "function_name": name, "function_version": None if moves else "7"}
    return change("aws_lambda_alias", before, after, {"function_version": True} if moves else {})


def machine(before, after=None, role="r", name="m", actions=None):
    def side(definition):
        return {
            "name": name,
            "arn": f"arn:aws:states:eu-west-1:1:stateMachine:{name}",
            "role_arn": f"arn:aws:iam::1:role/{role}",
            "definition": json.dumps(definition),
        }

    return change("aws_sfn_state_machine", side(before), side(after or before), actions=actions)


def policy(before=ANY, after=None, role="r"):
    def side(statements):
        return {"role": role, "name": "p", "policy": json.dumps({"Statement": statements})}

    return change("aws_iam_role_policy", side(before), side(after or before))


def plan(*changes):
    return {"format_version": "1.2", "resource_changes": list(changes)}


def call(target, nxt=None, **more):
    state = {"Type": "Task", "Resource": LAMBDA + target, **more}
    return state | ({"Next": nxt} if nxt else {"End": True})


def ask(nxt, path="$.review"):
    return {
        "Type": "Task",
        "Resource": "arn:aws:states:::sqs:sendMessage.waitForTaskToken",
        "Parameters": {"QueueUrl": "https://sqs/q", "MessageBody": {"token.$": "$$.Task.Token"}},
        "ResultPath": path,
        "Next": nxt,
    }


def flow(states, start=None, timeout=86400):
    found = {"StartAt": start or next(iter(states)), "States": states}
    return found | ({"TimeoutSeconds": timeout} if timeout else {})


def run(name="one", state="Ask", data=None, start="2026-01-01T10:00:00Z", machine="m"):
    return {
        "name": name,
        "executionArn": f"arn:aws:states:eu-west-1:1:execution:{machine}:{name}",
        "stateMachineArn": f"arn:aws:states:eu-west-1:1:stateMachine:{machine}",
        "startDate": start,
        "events": [
            {
                "id": 3,
                "type": "TaskStateEntered",
                "timestamp": start,
                "stateEnteredEventDetails": {"name": state, "input": json.dumps(data or {"job": "j"})},
            }
        ],
    }


def runs(*items, **more):
    return {"exportedAt": "2026-01-01T12:00:00Z", "executions": list(items), **more}


def needs(*names):
    return {"type": "object", "required": list(names)}


def contracts(starts=None, callbacks=None, **code):
    return {
        "code": {k.replace("__", ":").replace("_", "-"): v for k, v in code.items()},
        "callbacks": callbacks if callbacks is not None else {"Ask": {"ok": True}},
        "starts": starts or {"m": {"job": "new", "market": "GB"}},
    }
