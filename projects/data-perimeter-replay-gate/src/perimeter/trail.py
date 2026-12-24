"""Reads CloudTrail records into the requests and context keys a policy is evaluated on."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import unquote

from .org import Org
from .policy import MISSING, PolicyError, Request, Unknown, Value

MAX_RECORDS = 10_000

_PREFIX = {"monitoring": "cloudwatch", "email": "ses", "tagging": "tag"}
_ACTIONS = {
    "s3:ListObjects": ["s3:ListBucket"],
    "s3:ListObjectsV2": ["s3:ListBucket"],
    "s3:HeadBucket": ["s3:ListBucket"],
    "s3:HeadObject": ["s3:GetObject"],
    "s3:ListBuckets": ["s3:ListAllMyBuckets"],
    "s3:CopyObject": ["s3:GetObject", "s3:PutObject"],
    "s3:UploadPartCopy": ["s3:GetObject", "s3:PutObject"],
    "s3:CreateMultipartUpload": ["s3:PutObject"],
    "s3:UploadPart": ["s3:PutObject"],
    "s3:CompleteMultipartUpload": ["s3:PutObject"],
    "s3:DeleteObjects": ["s3:DeleteObject"],
    "bedrock:Converse": ["bedrock:InvokeModel"],
    "bedrock:ConverseStream": ["bedrock:InvokeModelWithResponseStream"],
    "lambda:Invoke": ["lambda:InvokeFunction"],
}
_BUCKET_ACTIONS = {"s3:ListBucket"}
OUTSIDE = "an organization that is not ours"


@dataclass
class Call:
    id: str
    time: datetime
    event: str
    account: str
    caller: str
    network: str
    requests: list[Request]
    failed: bool
    exempt: str | None
    invoked_by: str | None
    raw: dict[str, Any]

    @property
    def context(self) -> dict[str, Value]:
        return self.requests[0].context


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _actions(record: dict[str, Any]) -> list[str]:
    service = str(record["eventSource"]).split(".")[0]
    name = re.sub(r"20\d{6}(v\d+)?$", "", str(record["eventName"]))
    action = f"{_PREFIX.get(service, service)}:{name}"
    return _ACTIONS.get(action, [action])


def _s3_arn(partition: str, bucket: str, key: str | None = None) -> str:
    return f"arn:{partition}:s3:::{bucket}" + (f"/{key}" if key else "")


def _resource(record: dict[str, Any], action: str, org: Org) -> tuple[str | None, str | None]:
    """The ARN this action is judged on, and the account that owns it when the log says so."""
    params = _dict(record.get("requestParameters"))
    listed = [r for r in record.get("resources") or [] if isinstance(r, dict)]
    owner = next((str(r["accountId"]) for r in listed if r.get("accountId")), None)
    arn: str | None = None
    if action.startswith("s3:"):
        if action == "s3:GetObject" and params.get("x-amz-copy-source"):
            source = unquote(str(params["x-amz-copy-source"])).lstrip("/")
            arn = source if source.startswith("arn:") else _s3_arn(org.partition, source)
            owner = None
        else:
            want = "Bucket" if action in _BUCKET_ACTIONS else "Object"
            arn = next((r["ARN"] for r in listed if r.get("ARN") and want in str(r.get("type"))), None)
            if arn is None and params.get("bucketName"):
                key = None if want == "Bucket" else params.get("key")
                if want == "Bucket" or key:
                    arn = _s3_arn(org.partition, str(params["bucketName"]), key)
    else:
        arn = next((r["ARN"] for r in listed if r.get("ARN")), None)
    if owner is None and arn:
        parts = str(arn).split(":", 5)
        if len(parts) == 6:
            owner = parts[4] or org.resource_owners.get(parts[5].split("/")[0])
    return (str(arn) if arn else None), owner


def _caller(identity: dict[str, Any]) -> str | None:
    issuer = _dict(_dict(identity.get("sessionContext")).get("sessionIssuer"))
    if identity.get("type") in ("AssumedRole", "FederatedUser"):
        return issuer.get("arn")
    return identity.get("arn")


def _exempt(identity: dict[str, Any], caller: str | None, org: Org) -> str | None:
    if identity.get("type") == "AWSService":
        return "made by an AWS service itself"
    if caller and ":role/aws-service-role/" in caller:
        return "made by a service-linked role"
    account = str(identity.get("accountId") or "")
    if account == org.management:
        return "made from the management account"
    if not org.is_account(account):
        return "made by a caller outside the organization"
    return None


def _context(record: dict[str, Any], caller: str | None, first_call: dict[str, Any] | None, org: Org) -> dict:
    identity = _dict(record.get("userIdentity"))
    account = str(identity.get("accountId") or "")
    service = identity.get("invokedBy")
    role = org.roles.get(caller or "")
    not_listed = Unknown("the caller's role is not in the organization map")
    ctx: dict[str, Value] = {
        "aws:principalarn": [caller] if caller else Unknown("the record has no session issuer"),
        "aws:principalaccount": [account],
        "aws:principalorgid": [org.id],
        "aws:principalisawsservice": ["false"],
        "aws:requestedregion": [str(record.get("awsRegion"))],
        "aws:securetransport": ["true"] if record.get("tlsDetails") else Unknown("the record has no TLS details"),
        "aws:viaawsservice": ["false"],
        "aws:calledvia": MISSING,
    }
    mfa = _dict(_dict(identity.get("sessionContext")).get("attributes")).get("mfaAuthenticated")
    ctx["aws:multifactorauthpresent"] = [str(mfa).lower()] if mfa is not None else MISSING

    own_role = False
    if service:
        if role is None:
            ctx["aws:viaawsservice"] = ctx["aws:calledvia"] = not_listed
        elif role.used_by_service == service:
            own_role = True
        else:
            ctx["aws:viaawsservice"] = ["true"]
            ctx["aws:calledvia"] = [service]

    endpoint = record.get("vpcEndpointId")
    network_keys = ("aws:sourcevpc", "aws:sourcevpce", "aws:vpceaccount", "aws:vpceorgid")
    for key in network_keys:
        ctx[key] = MISSING
    ctx["aws:sourceip"] = [str(record.get("sourceIPAddress"))]
    if own_role:
        ctx["aws:sourceip"] = ["aws-service-address"]
    elif service:
        # The service repeats the caller's public address but never the endpoint the caller used.
        if first_call is None:
            ctx["aws:sourceip"] = Unknown("the call that started this one is not in the log")
        elif first_call.get("vpcEndpointId"):
            ctx["aws:sourceip"] = MISSING
        else:
            ctx["aws:sourceip"] = [str(first_call.get("sourceIPAddress"))]
    elif endpoint:
        ctx["aws:sourceip"] = MISSING
        ctx["aws:sourcevpce"] = [endpoint]
        known = org.endpoints.get(endpoint)
        if known:
            ctx["aws:sourcevpc"] = [known.vpc]
            ctx["aws:vpceaccount"] = [known.account]
            ctx["aws:vpceorgid"] = [org.id if org.node(known.account) else OUTSIDE]
        else:
            for key in ("aws:sourcevpc", "aws:vpceaccount", "aws:vpceorgid"):
                ctx[key] = Unknown(f"endpoint {endpoint} is not in the organization map")
    return ctx


class _Tags(dict):
    """Tag keys are open-ended, so they are answered on demand from the role list."""

    def __init__(self, base: dict, role: Any) -> None:
        super().__init__(base)
        self.role = role

    def get(self, key: str, default: Any = None) -> Any:
        if key.startswith("aws:principaltag/"):
            if self.role is None:
                return Unknown("the caller's role is not in the organization map")
            tags = {k.lower(): v for k, v in self.role.tags.items()}
            tag = tags.get(key.split("/", 1)[1])
            return MISSING if tag is None else [tag]
        return super().get(key, default)

    def __getitem__(self, key: str) -> Any:
        return self.get(key)


def _owned(ctx: _Tags, owner: str | None, org: Org) -> _Tags:
    out = _Tags(ctx, ctx.role)
    if owner is None:
        gap = Unknown("the record does not say who owns the resource")
        out["aws:resourceaccount"] = out["aws:resourceorgid"] = gap
    else:
        out["aws:resourceaccount"] = [owner]
        out["aws:resourceorgid"] = [org.id if org.node(owner) else OUTSIDE]
    return out


def _network(record: dict[str, Any], service: str | None, own_role: bool, org: Org) -> str:
    if service:
        return f"{service}, with its own role" if own_role else f"{service}, for the caller"
    endpoint = record.get("vpcEndpointId")
    if endpoint:
        known = org.endpoints.get(endpoint)
        if not known:
            return f"endpoint {endpoint}"
        return org.vpcs[known.vpc].name if known.vpc in org.vpcs else known.vpc
    return f"internet address {record.get('sourceIPAddress')}"


def _time(record: dict[str, Any], i: int) -> datetime:
    try:
        when = datetime.fromisoformat(str(record["eventTime"]))
    except ValueError:
        raise PolicyError(f"Log record {i + 1}: eventTime is not a date") from None
    if when.tzinfo is None:
        raise PolicyError(f"Log record {i + 1}: eventTime has no time zone")
    return when


def read_records(records: list[Any], org: Org) -> list[Call]:
    if len(records) > MAX_RECORDS:
        raise PolicyError(f"The log has {len(records):,} records; this replay takes at most {MAX_RECORDS:,}")
    timed = []
    for i, r in enumerate(records):
        need = ("eventTime", "eventSource", "eventName", "userIdentity")
        absent = [k for k in need if not (isinstance(r, dict) and r.get(k))]
        if absent or not isinstance(r["userIdentity"], dict):
            raise PolicyError(f"Log record {i + 1} has no usable {absent[0] if absent else 'userIdentity'}")
        issuer = _dict(_dict(r["userIdentity"].get("sessionContext")).get("sessionIssuer"))
        texts = [r.get("vpcEndpointId"), issuer.get("arn"), *(r["userIdentity"].get(k) for k in ("arn", "invokedBy"))]
        if not all(t is None or isinstance(t, str) for t in texts):
            raise PolicyError(f"Log record {i + 1}: ARNs, invokedBy and vpcEndpointId must be text")
        if not isinstance(r.get("resources") or [], list):
            raise PolicyError(f"Log record {i + 1}: resources must be a list")
        timed.append((_time(r, i), r))
    timed.sort(key=lambda t: t[0])

    calls = []
    direct: dict[tuple[str, str], dict[str, Any]] = {}
    for when, r in timed:
        identity = r["userIdentity"]
        caller = _caller(identity)
        service = identity.get("invokedBy")
        key = str(identity.get("accessKeyId") or "")
        # Older KMS records name the service only as "AWS Internal", so any earlier call by the key counts.
        first = direct.get((key, "" if service == "AWS Internal" else str(service))) if service and key else None
        if key and not service:
            direct[(key, str(r["eventSource"]))] = direct[(key, "")] = r
        role = org.roles.get(caller or "")
        base = _Tags(_context(r, caller, first, org), role)
        requests = []
        for action in _actions(r):
            arn, owner = _resource(r, action, org)
            requests.append(Request(action, arn, _owned(base, owner, org)))
        own = role is not None and service is not None and role.used_by_service == service
        calls.append(
            Call(
                id=str(r.get("eventID") or f"record {len(calls) + 1}"),
                time=when,
                event=f"{r['eventSource']} {r['eventName']}",
                account=str(identity.get("accountId") or ""),
                caller=caller or str(identity.get("arn") or identity.get("type") or "unknown caller"),
                network=_network(r, service, own, org),
                requests=requests,
                failed=bool(r.get("errorCode")),
                exempt=_exempt(identity, caller, org),
                invoked_by=service,
                raw=r,
            )
        )
    return calls


def records_from(document: Any) -> list[Any]:
    body = document.get("Records") if isinstance(document, dict) else document
    if not isinstance(body, list):
        raise PolicyError('The log must be a CloudTrail file: {"Records": [...]}')
    return body
