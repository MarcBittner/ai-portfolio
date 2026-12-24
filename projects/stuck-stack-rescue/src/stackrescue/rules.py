"""Why a rollback step failed, and whether the old state can be reached again."""
import re
import shlex
from dataclasses import dataclass

from .events import STACK, Case, Resource, child_name

# The ID of these is the name you give them, so one made by hand under the same name is accepted.
NAMED = {
    "AWS::SQS::Queue", "AWS::Logs::LogGroup", "AWS::IAM::Role", "AWS::DynamoDB::Table", "AWS::S3::Bucket",
    "AWS::Lambda::Function", "AWS::SNS::Topic", "AWS::CloudWatch::Alarm", "AWS::ECS::Cluster", "AWS::ECR::Repository",
    "AWS::RDS::DBParameterGroup", "AWS::RDS::DBSubnetGroup", "AWS::Events::Rule", "AWS::SSM::Parameter",
    "AWS::ECS::Service", "AWS::Kinesis::Stream", "AWS::EKS::Cluster", "AWS::RDS::DBInstance",
}
SERVICE_ID = re.compile(r"\b(?:sg|lt|subnet|i|vpc|vol|eni|ami|rtb|igw|nat|eipalloc|fs|fsap)-[0-9a-f]{8,17}\b")
MISSING = re.compile(r"does not exist|not found|NotFound|NonExistent|do not exist", re.IGNORECASE)
ACTIONS = ("skip", "repair", "wait", "decide", "leave")


@dataclass
class Verdict:
    kind: str
    action: str
    why: str
    how: str
    check: str = ""
    missing: str = ""


def _version(text: str) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", text)[:4])


def _q(text: str) -> str:
    return shlex.quote(" ".join(text.split()))


def _one_way(r: Resource, m: str) -> Verdict | None:
    engine = re.search(r"Cannot upgrade ([\w-]+) from ([\w.\-]+) to ([\w.\-]+)", m)
    if engine and _version(engine[3]) < _version(engine[2]):
        return Verdict(
            "one_way", "skip", f"The upgrade to {engine[1]} {engine[2]} finished. The database engine cannot go back to "
            f"{engine[3]}, however often you retry.",
            f"Skip it. It keeps running {engine[2]}, so the template has to say {engine[2]} before the next deploy.",
            f"aws rds describe-db-instances --db-instance-identifier {_q(r.physical)} "
            "--query 'DBInstances[0].[EngineVersion,DBInstanceStatus]' --output text"
            if r.type == "AWS::RDS::DBInstance" else "")
    kube = re.search(r"Unsupported Kubernetes minor version update from ([\d.]+) to ([\d.]+)", m)
    if kube and _version(kube[2]) < _version(kube[1]):
        return Verdict(
            "one_way", "skip", f"The control plane is already on Kubernetes {kube[1]} and this request to go back to "
            f"{kube[2]} was refused.",
            f"Skip it, then put {kube[1]} in the template before the next deploy.",
            f"aws eks describe-cluster --name {_q(r.physical)} --query cluster.version --output text")
    if re.search(r"storage size.{0,40}(cannot|can't|must not) be (less|smaller)|(cannot|can't) (shrink|decrease).{0,20}storage",
                 m, re.IGNORECASE):
        return Verdict("one_way", "skip", "The disk was already grown, and allocated storage cannot shrink.",
                       "Skip it, then put the larger size in the template before the next deploy.")
    runtime = re.search(r"runtime parameter of (\S+) is no longer supported", m)
    if runtime:
        return Verdict(
            "one_way", "skip", f"The old version runs on {runtime[1]}. The service no longer accepts updates to that runtime.",
            "Skip it. The new version of this function stays in production, so the template has to keep its new runtime "
            "and code.",
            f"aws lambda get-function-configuration --function-name {_q(r.physical)} "
            "--query '[Runtime,LastUpdateStatus]' --output text")
    return None


def _repairable(r: Resource, m: str, old: dict) -> Verdict | None:
    if re.search(r"not authorized to perform|AccessDenied|UnauthorizedOperation|Access Denied", m):
        action = re.search(r"perform:? ([a-z0-9-]+:\w+)", m)
        role = re.search(r"arn:(aws[\w-]*):sts::(\d+):assumed-role/([\w+=,.@-]+)/", m)
        what = action[1] if action else "the action named in the message"
        who = f"the role {role[3]}" if role else "the role that runs this stack"
        check = ""
        if action and role:
            arn = f"arn:{role[1]}:iam::{role[2]}:role/{role[3]}"
            check = (f"aws iam simulate-principal-policy --policy-source-arn {_q(arn)} --action-names {_q(action[1])} "
                     "--query 'EvaluationResults[].EvalDecision' --output text | grep -qx allowed")
        return Verdict("permission", "repair", f"{who[0].upper() + who[1:]} is not allowed to call {what}.",
                       f"Give {who} {what} again, then continue. The old state is still reachable.", check)
    if re.search(r"NoSuchKey|specified key does not exist", m):
        code = old.get("Properties", {}).get("Code", {})
        bucket, key = (code.get("S3Bucket"), code.get("S3Key")) if isinstance(code, dict) else (None, None)
        if isinstance(bucket, str) and isinstance(key, str):
            return Verdict(
                "missing_build", "repair", "The old build is no longer in the bucket, so the old version cannot be put back.",
                f"Put s3://{bucket}/{key} back: build that release again, or restore the object if the bucket keeps "
                "versions. Then continue.", f"aws s3api head-object --bucket {_q(bucket)} --key {_q(key)}")
        return Verdict("missing_build", "repair", "The old build is no longer in the bucket.",
                       "Put the object that the old template names back, then continue.")
    if re.search(r"(image|manifest).{0,120}(does not exist|not found)|CannotPullContainer|ImageNotFound", m, re.IGNORECASE):
        return Verdict("missing_image", "repair", "The old container image is no longer in the registry.",
                       "Push the image tag that the old template names again, then continue.")
    if re.search(r"security token.{0,40}(expired|invalid)|ExpiredToken", m, re.IGNORECASE):
        return Verdict("token", "repair", "The session that started the update has expired.",
                       "Sign in again and continue. Nothing is wrong with the resource.")
    if re.search(r"(KMS|key).{0,80}(is disabled|pending deletion|KMSInvalidState)", m):
        return Verdict("key", "repair", "The encryption key is disabled or waiting for deletion.",
                       "Cancel the deletion or enable the key, then continue.")
    if re.search(r"DependencyViolation|has a dependent object|has dependencies", m):
        return Verdict("in_use", "repair", "Something outside this stack uses the resource.",
                       "Detach what uses it, then continue.")
    if re.search(r"already exists", m):
        return Verdict("name_taken", "repair", "Something else took the old name.",
                       "Rename or remove the other one, then continue.")
    if re.search(r"Circuit Breaker|did not stabilize|failed to stabilize|SUCCESS signal|Exceeded attempts to wait", m):
        return Verdict("unhealthy", "repair", "The old version was put back but did not become healthy.",
                       "Find out why it does not start (service events, container or instance logs), fix that, then "
                       "continue.")
    return None


def _temporary(r: Resource, m: str) -> Verdict | None:
    if re.search(r"throughput decreases are limited|decreases in the same UTC day", m):
        return Verdict("daily_limit", "wait", "The table's capacity was lowered too often today.",
                       "Wait until an hour after the last decrease, or until midnight UTC. Then continue.")
    if re.search(r"Rate exceeded|Throttl|TooManyRequests|RequestLimitExceeded", m):
        return Verdict("throttled", "wait", "The service was called too often at that moment.",
                       "Wait a few minutes and continue. The resource is fine.")
    if re.search(r"storage-optimization|currently modify the storage|OperationAborted|ResourceConflict|"
                 r"ConcurrentModification|InvalidDBInstanceState|update is in progress|is being modified", m):
        return Verdict("busy", "wait", "The resource was still busy with another change.",
                       "Wait until its status is normal again, then continue.")
    if re.search(r"limit exceeded|LimitExceeded|quota", m, re.IGNORECASE):
        return Verdict("quota", "repair", "An account limit is reached.", "Free some of it or raise the limit, then continue.")
    return None


def _missing(r: Resource, m: str, case: Case, gone: dict[str, str]) -> Verdict | None:
    """gone maps the ID of a resource known to be deleted to its logical ID."""
    if not MISSING.search(m):
        return None
    if r.physical and r.physical in m:
        if r.type in NAMED:
            return Verdict("recreate", "repair", "Somebody deleted it outside the stack.",
                           f"Create one by hand with exactly the same name, {r.physical}, then continue. "
                           "Anything stored in it is not coming back.")
        return Verdict("gone", "skip", "Somebody deleted it outside the stack. Its ID was given by the service, so no new "
                       "one can take its place.",
                       "Skip it, then give it a new logical ID in the template so the next deploy creates it again.",
                       missing=r.physical)
    for physical, logical in gone.items():
        if physical in m:
            return Verdict("follows_gone", "skip", f"It needs {logical}, which was deleted.",
                           f"Skip it as well. It is repaired by the next deploy, once {logical} exists again.",
                           missing=physical)
    outside = SERVICE_ID.search(m)
    if outside:
        return Verdict("gone_reference", "skip", f"Its old settings point to {outside[0]}, which no longer exists and "
                       "cannot be made again under that ID.",
                       "Skip it, then point the template to something that exists before the next deploy.",
                       missing=outside[0])
    return Verdict("missing_target", "repair", "Something its old settings point to is missing.",
                   "Put back what the message names, then continue.")


def failed_verdict(r: Resource, case: Case, old: dict, gone: dict[str, str]) -> Verdict:
    m = r.reason[:4000]
    if r.type == STACK:
        child = child_name(r)
        if child not in case.stacks:
            return Verdict("no_events", "decide", "This nested stack failed, but its events are not here.",
                           f"Fetch the events of {child or 'the nested stack'} and paste them below the others.")
        if case.stacks[child].state in ("DELETE_IN_PROGRESS", "DELETE_COMPLETE", "DELETE_FAILED"):
            return Verdict("stack_deleted", "skip", "The nested stack itself was deleted.",
                           "Skip it. This is the only state in which AWS accepts a nested stack in the list.")
        return Verdict("echo", "leave", "It only repeats that something inside it failed.",
                       f"Nothing to do. It clears when the resources inside {child} are dealt with.")
    return (_one_way(r, m) or _repairable(r, m, old) or _temporary(r, m) or _missing(r, m, case, gone)
            or Verdict("unknown", "decide", "No rule here covers this message.",
                       "Look at the resource first. Then either mark it as repaired or choose to skip it."))


def untouched_verdict(r: Resource) -> Verdict:
    if r.rollback == "cancelled" or r.forward == "cancelled":
        return Verdict("cancelled", "leave", "Its change was cancelled because something else failed.",
                       "Nothing to do. AWS refuses it in the skip list, and rolls it back when its turn comes.")
    return Verdict("not_tried", "leave", "It failed on the way forward. Its rollback has not been tried yet.",
                   "Nothing to do yet. AWS only accepts a resource in the skip list after its rollback has failed.")
