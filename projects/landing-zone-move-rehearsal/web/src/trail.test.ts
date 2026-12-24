import { describe, expect, it } from "vitest";
import { parseTrail } from "./trail";

const role = (name: string) => ({ type: "AssumedRole", principalId: "AROAX:s", accountId: "111111111111", arn: `arn:aws:sts::111111111111:assumed-role/${name}/s`, sessionContext: { sessionIssuer: { type: "Role", arn: `arn:aws:iam::111111111111:role/${name}`, userName: name }, attributes: { mfaAuthenticated: "false" } } });
const rec = (over: object = {}) => ({ eventVersion: "1.11", eventTime: "2026-05-01T10:00:00Z", eventSource: "s3.amazonaws.com", eventName: "ListObjects", awsRegion: "us-east-2", sourceIPAddress: "10.20.1.4", recipientAccountId: "111111111111", userIdentity: role("app"), requestParameters: { bucketName: "reports" }, tlsDetails: { tlsVersion: "TLSv1.3" }, managementEvent: false, eventCategory: "Data", ...over });
const one = (over: object = {}) => parseTrail(JSON.stringify({ Records: [rec(over)] })).calls[0];

describe("CloudTrail records", () => {
  it.each([
    ["s3.amazonaws.com", "ListObjects", "s3:ListBucket"],
    ["s3.amazonaws.com", "PutBucketEncryption", "s3:PutEncryptionConfiguration"],
    ["s3.amazonaws.com", "UploadPart", "s3:PutObject"],
    ["lambda.amazonaws.com", "CreateFunction20150331", "lambda:CreateFunction"],
    ["lambda.amazonaws.com", "Invoke", "lambda:InvokeFunction"],
    ["monitoring.amazonaws.com", "PutMetricData", "cloudwatch:PutMetricData"],
    ["ec2.amazonaws.com", "CreateRoute", "ec2:CreateRoute"],
    ["apigateway.amazonaws.com", "CreateRestApi", null],
  ])("%s %s is IAM action %s", (eventSource, eventName, action) => expect(one({ eventSource, eventName }).action).toBe(action));

  it("uses the role, not the session, as aws:PrincipalArn", () => {
    const c = one();
    expect(c.principal).toBe("arn:aws:iam::111111111111:role/app");
    expect(c.keys).toMatchObject({ "aws:requestedregion": ["us-east-2"], "aws:sourceip": ["10.20.1.4"], "s3:tlsversion": ["1.3"] });
    expect("aws:principaltag/duty" in c.keys).toBe(false);
  });
  it("marks callers that service control policies do not reach", () => {
    expect(one({ userIdentity: { type: "AWSService", invokedBy: "backup.amazonaws.com" } }).exempt).toMatch(/AWS service/);
    const slr = role("x"); slr.sessionContext.sessionIssuer.arn = "arn:aws:iam::111111111111:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling";
    expect(one({ userIdentity: slr }).exempt).toMatch(/service-linked/);
    expect(one({ userIdentity: { ...role("x"), accountId: "999999999999" } }).exempt).toMatch(/another account/);
  });
  it("tells calls that worked from calls that were refused", () => {
    expect(one().outcome).toBe("ok");
    expect(one({ errorCode: "AccessDenied", errorMessage: "User: x is not authorized to perform: y with an explicit deny in a service control policy" }).outcome).toBe("denied-scp");
    expect(one({ errorCode: "Client.UnauthorizedOperation" }).outcome).toBe("denied");
    expect(one({ errorCode: "NoSuchKey" }).outcome).toBe("ok");
  });
  it("groups repeats and keeps the latest time", () => {
    const { calls, records } = parseTrail(JSON.stringify([rec(), rec({ eventTime: "2026-05-03T10:00:00Z" }), rec({ awsRegion: "us-west-2" })]));
    expect(records).toBe(3);
    expect(calls.map((c) => [c.region, c.count, c.lastSeen])).toEqual([["us-east-2", 2, "2026-05-03T10:00:00Z"], ["us-west-2", 1, "2026-05-01T10:00:00Z"]]);
  });
  it("reads lookup-events output and one record per line", () => {
    expect(parseTrail(JSON.stringify({ Events: [{ CloudTrailEvent: JSON.stringify(rec()) }] })).calls).toHaveLength(1);
    expect(parseTrail(`${JSON.stringify(rec())}\n${JSON.stringify(rec({ awsRegion: "us-west-2" }))}\n`).calls).toHaveLength(2);
  });
  it("counts what it leaves out instead of dropping it silently", () => {
    const r = parseTrail(JSON.stringify([rec(), { hello: 1 }, rec({ eventSource: "signin.amazonaws.com", eventName: "ConsoleLogin" }), null]));
    expect(r.calls).toHaveLength(1);
    expect(r.skipped).toEqual({ "not a CloudTrail record": 2, "sign-in event, not an IAM action": 1 });
  });
  it.each(["", "not json", "42", "{}"])("explains bad input %j", (t) => expect(() => parseTrail(t)).toThrow(/CloudTrail/));
  it("takes the instance type and metadata setting from RunInstances", () => {
    const c = one({ eventSource: "ec2.amazonaws.com", eventName: "RunInstances", requestParameters: { launchTemplate: { launchTemplateId: "lt-1" } }, responseElements: { instancesSet: { items: [{ instanceType: "t3.medium" }] } } });
    expect(c.targets[0]).toMatchObject({ arn: "arn:aws:ec2:us-east-2:111111111111:instance/*", keys: { "ec2:instancetype": ["t3.medium"] } });
    expect("ec2:metadatahttptokens" in c.targets[0].keys!).toBe(false);
  });
});
