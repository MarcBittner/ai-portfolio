import { buildSchema, parse } from "graphql";
import { describe, expect, it } from "vitest";
import { buildPlatformSchema, checkRules, platformSchema, workOut } from "../src/platform/access.ts";
import { typeDefs } from "../src/platform/schema.ts";
import { cases } from "./operations.ts";

const text = (n: { action: string; resource: string }) => `${n.action} ${n.resource}`;

describe("1. from an operation to permissions", () => {
  it("has at least 30 operations", () => expect(cases.length).toBeGreaterThanOrEqual(30));

  it.each(cases)("$name", ({ query, variables, needs, later, refuse }) => {
    const r = workOut(platformSchema, parse(query), variables ?? {});
    expect(r.needs.map(text).sort()).toEqual([...needs].sort());
    expect([...new Set(r.later.map((l) => l.action))].sort()).toEqual([...(later ?? [])].sort());
    expect(r.kind === "mutation" && r.later.length > 0).toBe(refuse ?? false);
  });

  it("says which line of the operation needs what", () => {
    const three = cases.find((c) => c.name.startsWith("three aliases"))!;
    const third = workOut(platformSchema, parse(three.query), {}).needs[2]!;
    expect(third).toMatchObject({ path: ["c"], line: 4 });
  });

  it("a fragment that repeats itself many times is refused, not expanded", () => {
    let q = `query { graph(id: "shop") { ...F0 } }`;
    for (let i = 0; i < 30; i++) q += ` fragment F${i} on Graph { a: id ...F${i + 1} ...F${i + 1} }`;
    q += ` fragment F30 on Graph { id }`;
    expect(() => workOut(platformSchema, parse(q), {})).toThrow(/too large/);
  });

  describe("a schema with a hole does not build", () => {
    const broken = (from: string, to: string) => {
      expect(typeDefs).toContain(from);
      return () => buildPlatformSchema(typeDefs.replace(from, to));
    };
    it("a field without a rule", () => expect(broken(`version: Int! @open(why: "a number, no content")`, "version: Int!")).toThrow(/Part\.version has no rule/));
    it("a rule on an interface", () => expect(broken("interface Readable { ref: ID! document: String }", `interface Readable { ref: ID! document: String @needs(action: "schema.read") }`)).toThrow(/Readable\.document/));
    it("an unknown action", () => expect(broken(`inviteMember(email: String!): InviteResult @needs(action: "member.invite")`, `inviteMember(email: String!): InviteResult @needs(action: "member.invent")`)).toThrow(/member\.invent/));
    it("a protected field that cannot be null", () => expect(broken(`requests: Int @needs`, `requests: Int! @needs`)).toThrow(/UsageReport\.requests.*null/));
    it("a place that is not named", () => expect(broken(`usage: UsageReport @open(why: "the fields below have the rule") @at`, `usage: UsageReport @open(why: "x")`)).toThrow(/Environment\.usage.*@at/));
    it("an argument that does not exist", () => expect(broken(`environment: "environments", part: "parts.part"`, `environment: "environments", part: "parts.name"`)).toThrow(/parts\.name/));
  });

  it("the plain graphql schema and ours have the same fields", () => {
    expect(Object.keys(buildSchema(typeDefs).getTypeMap()).sort()).toEqual(Object.keys(platformSchema.getTypeMap()).sort());
    expect(checkRules(platformSchema)).toEqual([]);
  });
});
