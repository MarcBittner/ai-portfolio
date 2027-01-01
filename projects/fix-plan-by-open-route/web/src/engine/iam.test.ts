import { describe, expect, it } from "vitest";
import { allowed, type Policy, type Principal } from "./iam";

const S3 = "arn:aws:s3:::exports/*";
const policy = (item: string, ...statements: object[]): Policy => ({ item, document: { Statement: statements } });
const who = (policies: Policy[], more: Partial<Principal> = {}): Principal => ({
  key: "role/r", kind: "role", name: "r", arn: "arn:aws:iam::1:role/r", policies, ...more,
});
const allow = (Action: unknown, Resource: unknown, more = {}) => ({ Effect: "Allow", Action, Resource, ...more });
const deny = (Action: unknown, Resource: unknown, more = {}) => ({ Effect: "Deny", Action, Resource, ...more });

describe("who may read what", () => {
  it("gives nothing without a statement that allows it", () => {
    expect(allowed(who([]), "s3:GetObject", S3)).toBeNull();
    expect(allowed(who([policy("a", allow("s3:PutObject", "*"))]), "s3:GetObject", S3)).toBeNull();
  });
  it("matches wildcards, ignores case in actions, keeps it in resources", () => {
    expect(allowed(who([policy("a", allow("S3:get*", "arn:aws:s3:::exp*"))]), "s3:GetObject", S3)?.needs).toEqual([["a"]]);
    expect(allowed(who([policy("a", allow("s3:GetObject", "arn:aws:s3:::EXPORTS/*"))]), "s3:GetObject", S3)).toBeNull();
  });
  it("counts a right to part of a bucket as a way to its data", () => {
    expect(allowed(who([policy("a", allow("s3:GetObject", "arn:aws:s3:::exports/2026/*"))]), "s3:GetObject", S3)).not.toBeNull();
    expect(allowed(who([policy("a", allow("s3:GetObject", "arn:aws:s3:::exports"))]), "s3:GetObject", S3)).toBeNull();
  });
  it("names both policies when either one is enough", () => {
    const p = who([policy("a", allow("s3:*", "*")), policy("b", allow("s3:GetObject", "*"))]);
    expect(allowed(p, "s3:GetObject", S3)?.needs).toEqual([["a", "b"]]);
  });
  it("lets an explicit deny win, but only when it covers the whole store", () => {
    const a = policy("a", allow("*", "*"));
    expect(allowed(who([a, policy("d", deny("s3:Get*", "arn:aws:s3:::exports/*"))]), "s3:GetObject", S3)).toBeNull();
    expect(allowed(who([a, policy("d", deny("s3:Get*", "arn:aws:s3:::exports/hr/*"))]), "s3:GetObject", S3)).not.toBeNull();
  });
  it("reads NotAction and NotResource", () => {
    const na = { Effect: "Allow", NotAction: "iam:*", Resource: "*" };
    expect(allowed(who([policy("a", na)]), "s3:GetObject", S3)).not.toBeNull();
    expect(allowed(who([policy("a", na)]), "iam:PutRolePolicy", "x")).toBeNull();
    const nr = { Effect: "Allow", Action: "s3:*", NotResource: "arn:aws:s3:::exports/*" };
    expect(allowed(who([policy("a", nr)]), "s3:GetObject", S3)).toBeNull();
  });
  it("knows that a stolen password without MFA does not pass an MFA condition", () => {
    const user = (Condition: object, Effect = "Allow") =>
      who([policy("base", ...(Effect === "Deny" ? [allow("*", "*")] : [])), policy("a", { Effect, Action: "*", Resource: "*", Condition })], { kind: "user" });
    expect(allowed(user({ Bool: { "aws:MultiFactorAuthPresent": "true" } }), "s3:GetObject", S3)).toBeNull();
    expect(allowed(user({ BoolIfExists: { "aws:MultiFactorAuthPresent": "false" } }, "Deny"), "s3:GetObject", S3)).toBeNull();
  });
  it("treats a missing MFA key on a machine role the way AWS does", () => {
    const role = (op: string) => who([policy("a", allow("*", "*", { Condition: { [op]: { "aws:MultiFactorAuthPresent": "true" } } }))]);
    expect(allowed(role("Bool"), "s3:GetObject", S3)).toBeNull();
    expect(allowed(role("BoolIfExists"), "s3:GetObject", S3)).not.toBeNull();
  });
  it("assumes the worst about a condition it cannot judge, and says so", () => {
    const c = { Condition: { IpAddress: { "aws:SourceIp": "198.51.100.0/24" } } };
    expect(allowed(who([policy("a", allow("*", "*", c))]), "s3:GetObject", S3)?.assumed.join()).toContain("aws:SourceIp");
    const denied = allowed(who([policy("a", allow("*", "*")), policy("d", deny("*", "*", c))]), "s3:GetObject", S3);
    expect(denied?.assumed.join()).toContain("aws:SourceIp");
  });
  it("needs the permissions boundary to agree", () => {
    const a = policy("a", allow("*", "*"));
    expect(allowed(who([a], { boundary: policy("b", allow("ec2:*", "*")) }), "s3:GetObject", S3)).toBeNull();
    expect(allowed(who([a], { boundary: policy("b", allow("s3:*", "*")) }), "s3:GetObject", S3)).not.toBeNull();
  });
});
