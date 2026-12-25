import { buildSchema } from "graphql";
import { describe, expect, it } from "vitest";
import { judge, readOperations } from "./judge";

const base = `
  type Query { item(id: ID!, size: Size): Item  find(input: FindInput!): [Node!]! }
  enum Size { S M L }
  input FindInput { text: String! }
  interface Node { id: ID! }
  type Item implements Node { id: ID! name: String! count: Int! kind: Kind! owner: Owner tags: [String!]! }
  type Owner implements Node { id: ID! name: String }
  enum Kind { A B }
`;
const run = (change: (s: string) => string, op: string) => {
  const ops = readOperations(`# apps: x *\n${op}`);
  return judge(buildSchema(base), buildSchema(change(base)), ops[0]!).breaks.map((b) => [b.kind, b.at, b.path]);
};
const q = "query Q($id: ID!) { item(id: $id) { id name count kind owner { name } } }";

describe("what breaks an app that is already installed", () => {
  it("nothing, when the change only adds or touches unused fields", () => {
    expect(run((s) => s.replace("name: String! count", "name: String! extra: Int count"), q)).toEqual([]);
    expect(run((s) => s.replace("tags: [String!]!", ""), q)).toEqual([]);
  });
  it("a removed field: the server refuses the whole request", () => {
    expect(run((s) => s.replace("count: Int!", ""), q)).toEqual([["refused", "Item.count", "item.count"]]);
  });
  it("a changed value type passes validation and still cannot be read", () => {
    const got = judge(buildSchema(base), buildSchema(base.replace("count: Int!", "count: String!")), readOperations(`# apps: x *\n${q}`)[0]!);
    expect(got.breaks.map((b) => [b.kind, b.at])).toEqual([["unreadable", "Item.count"]]);
    expect(got.passesValidation).toBe(true);
  });
  it("an ID that becomes a String is the same text on the wire", () => {
    expect(run((s) => s.replace("type Item implements Node { id: ID!", "type Item { id: String!"), q)).toEqual([]);
  });
  it("a value that may now be missing", () => {
    expect(run((s) => s.replace("name: String! count", "name: String count"), q)).toEqual([["may", "Item.name", "item.name"]]);
    // the other way round is safe
    expect(run((s) => s.replace("owner: Owner tags", "owner: Owner! tags"), q)).toEqual([]);
  });
  it("a list that becomes a single value", () => {
    expect(run((s) => s.replace("tags: [String!]!", "tags: String!"), "{ item(id: 1) { tags } }")).toEqual([["unreadable", "Item.tags", "item.tags"]]);
  });
  it("a new enum value the app does not know, only where it is received", () => {
    expect(run((s) => s.replace("{ A B }", "{ A B C }"), q)).toEqual([["may", "Kind.C", "item.kind"]]);
    expect(run((s) => s.replace("{ S M L }", "{ S M L XL }"), q)).toEqual([]);
  });
  it("arguments: a new required one, a removed one, a removed value", () => {
    expect(run((s) => s.replace("size: Size)", "size: Size, lang: String!)"), q)).toEqual([["refused", "Query.item(lang)", "item"]]);
    expect(run((s) => s.replace("size: Size)", 'size: Size, lang: String! = "en")'), q)).toEqual([]);
    expect(run((s) => s.replace(", size: Size", ""), "{ item(id: 1, size: S) { id } }")).toEqual([["refused", "Query.item(size)", "item"]]);
    expect(run((s) => s.replace("{ S M L }", "{ M L }"), "{ item(id: 1, size: S) { id } }")).toEqual([["refused", "Size.S", "item"]]);
  });
  it("a new required field in an input the app builds itself", () => {
    const find = "query F($input: FindInput!) { find(input: $input) { id } }";
    expect(run((s) => s.replace("text: String! }", "text: String! lang: String! }"), find)).toEqual([["refused", "FindInput.lang", "$input"]]);
    expect(run((s) => s.replace("text: String! }", "text: String! lang: String }"), find)).toEqual([]);
  });
  it("looks through fragments and aliases", () => {
    const f = "query F($input: FindInput!) { find(input: $input) { ...P } } fragment P on Node { id ... on Item { total: count } }";
    expect(run((s) => s.replace("count: Int!", ""), f)).toEqual([["refused", "Item.count", "find.total"]]);
  });
  it("reports what the walk does not cover through the validator", () => {
    // the variable is optional in the app, the argument becomes required
    expect(run((s) => s.replace("size: Size)", "size: Size!)"), "query V($s: Size) { item(id: 1, size: $s) { id } }"))
      .toEqual([["refused", "Query.item(size)", "item"]]);
  });
});

describe("reading the operations file", () => {
  it("needs a name and an apps line", () => {
    expect(() => readOperations("query A { me }")).toThrow(/A.*apps/);
    expect(() => readOperations("# apps: x *\n{ me }").length).not.toThrow();
    expect(() => readOperations("# apps: x *\nquery {")).toThrow(/line 2/);
    expect(() => readOperations("")).toThrow(/no operation/i);
  });
});
