import { describe, expect, it } from "vitest";
import { type Call, type Policy, decide, statementMatches } from "./iam";

const NOW = "2026-06-01T00:00:00Z";
const call = (over: Partial<Call> = {}): Call => ({
  id: "c", account: "111111111111", source: "log", service: "ec2", action: "ec2:RunInstances", eventName: "RunInstances",
  region: "us-east-2", principal: "arn:aws:iam::111111111111:role/app", exempt: null, count: 1, lastSeen: NOW, outcome: "ok", raw: null,
  keys: { "aws:requestedregion": ["us-east-2"], "aws:principalarn": ["arn:aws:iam::111111111111:role/app"] },
  targets: [{ arn: null }], ...over,
});
const deny = (rest: object) => ({ Sid: "S", Effect: "Deny" as const, Action: "*", Resource: "*", ...rest });
const match = (rest: object, over: Partial<Call> = {}) => { const c = call(over); return statementMatches(deny(rest), c, c.targets[0], NOW).result; };

describe("condition operators, worked out by hand", () => {
  const keys = (k: Call["keys"]) => ({ keys: k });
  it.each([
    ["value in the list", { StringEquals: { "aws:RequestedRegion": ["us-east-2", "us-west-2"] } }, { "aws:requestedregion": ["us-east-2"] }, "yes"],
    ["value not in the list", { StringEquals: { "aws:RequestedRegion": "us-west-2" } }, { "aws:requestedregion": ["us-east-2"] }, "no"],
    ["negated: any listed value stops the match", { StringNotEquals: { "aws:RequestedRegion": ["us-east-2", "us-west-2"] } }, { "aws:requestedregion": ["us-west-2"] }, "no"],
    ["negated with an absent key matches", { StringNotEquals: { "aws:PrincipalTag/duty": "net" } }, { "aws:principaltag/duty": null }, "yes"],
    ["positive with an absent key does not match", { StringEquals: { "aws:PrincipalTag/duty": "net" } }, { "aws:principaltag/duty": null }, "no"],
    ["positive IfExists with an absent key matches", { StringEqualsIfExists: { "aws:PrincipalTag/duty": "net" } }, { "aws:principaltag/duty": null }, "yes"],
    ["a key the log does not hold is unknown, never a guess", { StringNotEquals: { "aws:PrincipalTag/duty": "net" } }, {}, "unknown"],
    ["one false condition settles it although another is unknown", { StringNotEquals: { "aws:PrincipalTag/duty": "net" }, StringEquals: { "aws:RequestedRegion": "eu-west-1" } }, { "aws:requestedregion": ["us-east-2"] }, "no"],
    ["StringLike globs", { StringNotLike: { "ec2:InstanceType": ["t3.*", "m7g.large"] } }, { "ec2:instancetype": ["m7g.xlarge"] }, "yes"],
    ["Null true means absent", { Null: { "aws:MultiFactorAuthAge": "true" } }, { "aws:multifactorauthage": null }, "yes"],
    ["Bool", { Bool: { "aws:SecureTransport": "false" } }, { "aws:securetransport": ["true"] }, "no"],
    ["Numeric", { NumericLessThan: { "s3:TlsVersion": "1.2" } }, { "s3:tlsversion": ["1.1"] }, "yes"],
    ["IP range", { NotIpAddress: { "aws:SourceIp": ["10.20.0.0/16"] } }, { "aws:sourceip": ["10.21.0.4"] }, "yes"],
    ["ForAnyValue", { "ForAnyValue:StringEquals": { "aws:TagKeys": ["a"] } }, { "aws:tagkeys": ["b", "a"] }, "yes"],
    ["ForAllValues with an absent key matches", { "ForAllValues:StringEquals": { "aws:TagKeys": ["a"] } }, { "aws:tagkeys": null }, "yes"],
    ["policy variables are not resolved", { StringEquals: { "aws:username": "${aws:PrincipalTag/x}" } }, { "aws:username": ["x"] }, "unknown"],
    ["an operator this tool does not know", { BinaryEquals: { k: "QQ==" } }, { k: ["QQ=="] }, "unknown"],
  ] as const)("%s", (_n, Condition, k, want) => expect(match({ Condition }, keys(k as never))).toBe(want));

  it("compares ARNs part by part, so a wildcard does not reach across a colon", () => {
    const c = { ArnLike: { "aws:PrincipalArn": "arn:aws:iam::*:role/deploy-*" } };
    expect(match({ Condition: c }, keys({ "aws:principalarn": ["arn:aws:iam::111111111111:role/deploy-a"] }))).toBe("yes");
    expect(match({ Condition: { ArnLike: { "aws:PrincipalArn": "arn:*:role/deploy-a" } } }, keys({ "aws:principalarn": ["arn:aws:iam::111111111111:role/deploy-a"] }))).toBe("no");
  });
  it("reads aws:CurrentTime from the date of the rehearsal", () => {
    expect(match({ Condition: { DateGreaterThan: { "aws:CurrentTime": "2026-05-31T00:00:00Z" } } })).toBe("yes");
    expect(match({ Condition: { DateGreaterThan: { "aws:CurrentTime": "2026-06-02T00:00:00Z" } } })).toBe("no");
  });
});

describe("actions and resources", () => {
  it("ignores case, takes wildcards anywhere, and inverts NotAction", () => {
    expect(match({ Action: "EC2:runinstances" })).toBe("yes");
    expect(match({ Action: "ec2:*Instances" })).toBe("yes");
    expect(match({ Action: undefined, NotAction: ["iam:*", "ec2:*"] })).toBe("no");
  });
  it("answers unknown for a specific action when the log event has no known action, but still rules out other services", () => {
    const over = { service: "apigateway", action: null };
    expect(match({ Action: "apigateway:POST" }, over)).toBe("unknown");
    expect(match({ Action: "apigateway:*" }, over)).toBe("yes");
    expect(match({ Action: "s3:*" }, over)).toBe("no");
  });
  it("needs an ARN to match a specific resource", () => {
    const Resource = "arn:aws:s3:::reports/*";
    expect(match({ Resource })).toBe("unknown");
    expect(match({ Resource }, { targets: [{ arn: "arn:aws:s3:::reports/a.csv" }] })).toBe("yes");
    expect(match({ Resource: undefined, NotResource: Resource }, { targets: [{ arn: "arn:aws:s3:::reports/a.csv" }] })).toBe("no");
  });
});

describe("the path from the root to the account", () => {
  const full: Policy = { id: "full", name: "Full", doc: { Version: "2012-10-17", Statement: [{ Effect: "Allow", Action: "*", Resource: "*" }] } };
  const s3only: Policy = { id: "s3", name: "S3", doc: { Version: "2012-10-17", Statement: [{ Sid: "A", Effect: "Allow", Action: "s3:*", Resource: "*" }] } };
  const noEc2: Policy = { id: "no", name: "No EC2", doc: { Version: "2012-10-17", Statement: [{ Sid: "D", Effect: "Deny", Action: "ec2:*", Resource: "*" }] } };
  const lvl = (id: string, ...policies: Policy[]) => ({ id, name: id, policies });

  it("allows only when every level allows", () => {
    expect(decide([lvl("root", full), lvl("ou", full), lvl("acct", full)], call(), NOW).result).toBe("allowed");
    const d = decide([lvl("root", full), lvl("ou", s3only), lvl("acct", full)], call(), NOW);
    expect(d.result).toBe("blocked");
    expect(d.causes).toMatchObject([{ kind: "no-allow", nodeId: "ou" }]);
  });
  it("lets a deny at any level win and names every cause", () => {
    const d = decide([lvl("root", full, noEc2), lvl("ou", s3only), lvl("acct", full)], call(), NOW);
    expect(d.causes.map((c) => [c.kind, c.nodeId, c.sid])).toEqual([["deny", "root", "D"], ["no-allow", "ou", null]]);
  });
  it("never applies to exempt callers", () => {
    expect(decide([lvl("root", noEc2)], call({ exempt: "service-linked role" }), NOW).result).toBe("allowed");
  });
  it("blocks the call if one of the resources it needs is denied", () => {
    // The well-known trap: an instance-type rule on Resource "*" also denies the volume and the network interface,
    // because those have no instance type and a negated operator matches an absent key.
    const targets = [{ arn: "arn:aws:ec2:us-east-2:1:instance/*", keys: { "ec2:instancetype": ["t3.small"] } }, { arn: "arn:aws:ec2:us-east-2:1:volume/*", keys: { "ec2:instancetype": null } }];
    const rule = (Resource: string): Policy => ({ id: "t", name: "t", doc: { Version: "2012-10-17", Statement: [{ Sid: "T", Effect: "Deny", Action: "ec2:RunInstances", Resource, Condition: { StringNotLike: { "ec2:InstanceType": "t3.*" } } }] } });
    expect(decide([lvl("root", full, rule("*"))], call({ targets }), NOW).result).toBe("blocked");
    expect(decide([lvl("root", full, rule("arn:aws:ec2:*:*:instance/*"))], call({ targets }), NOW).result).toBe("allowed");
  });
  it("says unknown and names the missing key", () => {
    const tag: Policy = { id: "g", name: "g", doc: { Version: "2012-10-17", Statement: [{ Sid: "G", Effect: "Deny", Action: "ec2:*", Resource: "*", Condition: { StringNotEquals: { "aws:PrincipalTag/duty": "net" } } }] } };
    const d = decide([lvl("root", full, tag)], call(), NOW);
    expect(d.result).toBe("unknown");
    expect(d.causes[0]).toMatchObject({ sid: "G", missing: ["aws:PrincipalTag/duty"] });
  });
});
