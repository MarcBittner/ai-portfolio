"""How a CloudTrail record becomes the request context a service control policy sees."""

import copy

from perimeter import sample
from perimeter.org import parse_org
from perimeter.policy import MISSING, Unknown
from perimeter.trail import read_records

ORG = parse_org(sample.org_text())
ACCOUNT = "100000000101"


def record(**over):
    base = {
        "eventID": "e1",
        "eventTime": "2026-11-30T01:00:00Z",
        "eventSource": "s3.amazonaws.com",
        "eventName": "GetObject",
        "awsRegion": "us-gov-west-1",
        "sourceIPAddress": "203.0.113.9",
        "recipientAccountId": ACCOUNT,
        "userIdentity": {
            "type": "AssumedRole",
            "accountId": ACCOUNT,
            "arn": f"arn:aws-us-gov:sts::{ACCOUNT}:assumed-role/reporting-query/s",
            "accessKeyId": "ASIAEXAMPLE1",
            "sessionContext": {
                "sessionIssuer": {"arn": f"arn:aws-us-gov:iam::{ACCOUNT}:role/reporting-query"},
                "attributes": {"mfaAuthenticated": "false"},
            },
        },
        "resources": [
            {"type": "AWS::S3::Object", "ARN": "arn:aws-us-gov:s3:::records-cui/a"},
            {"type": "AWS::S3::Bucket", "ARN": "arn:aws-us-gov:s3:::records-cui", "accountId": ACCOUNT},
        ],
    }
    base.update(over)
    return base


def one(*records):
    return read_records(list(records), ORG)[-1]


def service_call(role, service, **over):
    r = record(sourceIPAddress=service, **over)
    r["userIdentity"] = copy.deepcopy(r["userIdentity"])
    r["userIdentity"]["invokedBy"] = service
    r["userIdentity"]["sessionContext"]["sessionIssuer"]["arn"] = f"arn:aws-us-gov:iam::{ACCOUNT}:role/{role}"
    return r


def test_a_public_call_has_an_address_and_no_vpc():
    ctx = one(record()).context
    assert ctx["aws:sourceip"] == ["203.0.113.9"]
    assert ctx["aws:sourcevpc"] is MISSING
    assert ctx["aws:viaawsservice"] == ["false"]


def test_an_endpoint_call_has_a_vpc_and_no_public_address():
    ctx = one(record(vpcEndpointId="vpce-0west-s3", sourceIPAddress="10.20.1.4")).context
    assert ctx["aws:sourcevpc"] == ["vpc-0prod-west"]
    assert ctx["aws:sourceip"] is MISSING


def test_an_endpoint_nobody_mapped_is_unknown_not_fine():
    ctx = one(record(vpcEndpointId="vpce-0nobody")).context
    assert isinstance(ctx["aws:sourcevpc"], Unknown)


def test_a_service_acting_for_the_caller_differs_from_a_service_using_its_own_role():
    acting = one(service_call("reporting-query", "athena.amazonaws.com")).context
    own = one(service_call("service-role/backup-copy", "backup.amazonaws.com")).context
    assert acting["aws:viaawsservice"] == ["true"]
    assert own["aws:viaawsservice"] == ["false"]


def test_a_role_that_is_not_in_the_map_leaves_the_question_open():
    ctx = one(service_call("never-listed", "athena.amazonaws.com")).context
    assert isinstance(ctx["aws:viaawsservice"], Unknown)
    assert isinstance(ctx["aws:principaltag/team"], Unknown)


def test_a_call_made_for_the_caller_keeps_the_public_address_of_the_first_call():
    start = record(eventSource="athena.amazonaws.com", eventName="StartQueryExecution", resources=[])
    follow = service_call("reporting-query", "athena.amazonaws.com", eventTime="2026-11-30T01:00:05Z")
    assert one(start, follow).context["aws:sourceip"] == ["203.0.113.9"]
    through_endpoint = {**start, "vpcEndpointId": "vpce-0west-athena", "sourceIPAddress": "10.20.1.9"}
    ctx = one(through_endpoint, follow).context
    assert ctx["aws:sourceip"] is MISSING and ctx["aws:sourcevpc"] is MISSING
    assert isinstance(one(follow).context["aws:sourceip"], Unknown)


def test_who_service_control_policies_never_touch():
    assert one(record(userIdentity={"type": "AWSService", "invokedBy": "cloudtrail.amazonaws.com"})).exempt
    linked = service_call("aws-service-role/rds.amazonaws.com/AWSServiceRoleForRDS", "rds.amazonaws.com")
    assert "service-linked" in one(linked).exempt
    mgmt = record()
    mgmt["userIdentity"] = {**mgmt["userIdentity"], "accountId": ORG.management}
    assert "management" in one(mgmt).exempt
    outsider = record()
    outsider["userIdentity"] = {**outsider["userIdentity"], "accountId": "999999999999"}
    assert "outside" in one(outsider).exempt
    assert one(record()).exempt is None


def test_event_names_become_iam_actions():
    def actions(source, name, **over):
        return [r.action for r in one(record(eventSource=source, eventName=name, **over)).requests]

    assert actions("s3.amazonaws.com", "ListObjectsV2") == ["s3:ListBucket"]
    assert actions("s3.amazonaws.com", "UploadPart") == ["s3:PutObject"]
    assert actions("bedrock.amazonaws.com", "Converse") == ["bedrock:InvokeModel"]
    assert actions("lambda.amazonaws.com", "UpdateFunctionCode20150331v2") == ["lambda:UpdateFunctionCode"]
    assert actions("monitoring.amazonaws.com", "PutMetricAlarm") == ["cloudwatch:PutMetricAlarm"]


def test_a_copy_is_judged_as_a_read_and_a_write():
    r = record(eventName="CopyObject", requestParameters={"x-amz-copy-source": "records-cui/a"})
    got = {(q.action, q.resource) for q in one(r).requests}
    assert got == {
        ("s3:GetObject", "arn:aws-us-gov:s3:::records-cui/a"),
        ("s3:PutObject", "arn:aws-us-gov:s3:::records-cui/a"),
    }


def test_owner_of_the_resource():
    assert one(record()).context["aws:resourceorgid"] == [ORG.id]
    outside = [{"type": "AWS::S3::Object", "ARN": "arn:aws-us-gov:s3:::elsewhere/a", "accountId": "888888888888"}]
    assert one(record(resources=outside)).context["aws:resourceorgid"] != [ORG.id]
    unowned = [{"type": "AWS::S3::Object", "ARN": "arn:aws-us-gov:s3:::elsewhere/a"}]
    assert isinstance(one(record(resources=unowned)).context["aws:resourceorgid"], Unknown)
