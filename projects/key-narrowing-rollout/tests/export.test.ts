import { describe, expect, it } from "vitest";
import { analyseExport, grantsFile, parseCsv, titleOf } from "../src/csv.ts";

const head = "time,action,resource type,resource id,actor type,key id,graph id";
const day = (d: number, h = 9) => new Date(Date.UTC(2026, 8, 1 + d, h)).toISOString();
const file = [head,
  ...Array.from({ length: 80 }, (_, i) => `${day(i)},schema.publish,part,prod/orders,api_key,deploy,shop`),
  `${day(3)},schema.publish,part,prod/payments,api_key,deploy,shop`,
  ...Array.from({ length: 5 }, (_, i) => `${day(i)},schema.publish,part,prod/orders,api_key,old-one,shop`),
  `${day(5)},member.invite,organisation,org,user,anna,`,
  `${day(6)},key.create,key,spare,api_key,deploy,`,
  `not a date,x,y,z,api_key,deploy,shop`].join("\n");

describe("an audit export", () => {
  it("a file without a key says so, and names no dates it does not have", () => {
    expect(titleOf(analyseExport(head, {}, []))).toBe("No key in this file");
    expect(titleOf(analyseExport(file, {}, []))).toBe("2 keys, 2026-09-01 to 2026-11-19");
  });

  it("gives per key what to grant, what was seen once, and keys nobody uses", () => {
    const r = analyseExport(file, {}, []);
    expect(r.keys.map((k) => k.key)).toEqual(["deploy", "old-one"]);
    expect(r.keys[0]!.grants[1]).toMatchObject({ action: "schema.publish", kind: "list", resources: ["shop/prod/orders", "shop/prod/payments"] });
    expect(r.keys[0]!.once.map((o) => o.pair.join(" "))).toEqual(["schema.publish shop/prod/payments", "key.create spare"]);
    expect(r.unused.map((u) => u.key)).toEqual(["old-one", "spare"]);
    expect(r.skipped).toEqual([{ reason: "done by a person, not a key", rows: 1 }, { reason: "no readable time", rows: 1 }]);
    expect(r.noReads).toBe(true);
    expect(r.notes[0]).toMatch(/changes only, no reads/);
    expect(grantsFile(r).revoke).toEqual(["old-one", "spare"]);
  });
  it("finds columns with other names, and asks for the ones it cannot find", () => {
    const other = file.replace(head, "createdAt,event_type,target-type,target_id,who,actorId,graph");
    expect(analyseExport(other).keys).toHaveLength(3);
    const odd = analyseExport(file.replace(head, "a,b,c,d,e,f,g"));
    expect(odd.missing).toEqual(["time", "action", "resource id", "key id"]);
    expect(analyseExport(file.replace(head, "a,b,c,d,e,f,g"), { "time": "a", "action": "b", "resource type": "c", "resource id": "d", "actor type": "e", "key id": "f", "graph id": "g" }).keys).toHaveLength(2);
  });
  it("never proposes more than the names seen, because the file cannot say what else exists", () => {
    const previews = [head, ...Array.from({ length: 80 }, (_, i) => `${day(i)},environment.delete,environment,pr-${i},api_key,bot,shop`)].join("\n");
    const [bot] = analyseExport(previews).keys;
    expect(bot!.grants.map((g) => g.kind)).toEqual(["list"]);
    expect(bot!.offers.map((o) => o.grant.resources[0])).toEqual(["shop/pr-"]);
  });
  it("a list of all keys finds the ones that did nothing", () => {
    expect(analyseExport(file, {}, ["deploy", "ghost"]).unused.map((u) => u.key)).toContain("ghost");
  });
  it("reads quotes, line breaks in cells, semicolons and a byte order mark", () => {
    expect(parseCsv('\ufeffa,b\r\n"x ""y""\n z",2\r\n')).toEqual([["a", "b"], ['x "y"\n z', "2"]]);
    expect(parseCsv("a;b\n1;2")).toEqual([["a", "b"], ["1", "2"]]);
    expect(() => parseCsv('a,b\n"x')).toThrow(/never closed/);
  });
});
