import { expect, test } from "vitest";
import plan from "../../src/pathcheck/sample/plan.json";
import { stripPlan } from "./strip";
import type { PathRow, Report } from "./types";
import { after, headline, sorted } from "./view";

const reads = { types: ["azurerm_subnet", "aws_vpn_connection"], keys: ["id", "name", "tags", "Name", "subnet_id", "tunnel1_address"], not_followed: "^azurerm_express_route" };
const row = (verdict: PathRow["verdict"], more: Partial<PathRow> = {}) => ({ id: verdict, verdict, new: false, after: { state: "closed", starts: 1, failing_names: [] }, ...more }) as unknown as PathRow;
const report = (decision: Report["decision"], paths: PathRow[], unlisted = 0) => ({ decision, paths, findings: [], unlisted: Array(unlisted).fill({}) }) as unknown as Report;

test("the headline counts what goes wrong", () => {
  const h = headline(report("stop", [row("breaks"), row("breaks"), row("opens"), row("missing"), row("works")]));
  expect(h.title).toBe("Do not apply this plan");
  expect(h.text).toBe("2 working paths break. 1 closed path opens. 1 new path does not work yet.");
});

test("a clean list still points at changes nobody listed", () => {
  expect(headline(report("go", [row("works"), row("shut")], 1)).text).toBe("All 2 paths on your list do what they should. 1 other connection still changes, see below.");
});

test("a path that fails for one subnet says which", () => {
  const p = row("breaks", { after: { state: "partly", starts: 2, failing_names: ["zone-b"] } as PathRow["after"] });
  expect(after(p)).toBe("Breaks for zone-b");
  expect(sorted([row("works"), p])[0]).toBe(p);
});

test("secrets do not leave the browser", () => {
  const change = (after: object) => ({ actions: ["create"], before: null, after, after_unknown: {} });
  const doc = {
    variables: { key: { value: "hunter2" } },
    resource_changes: [
      { address: "aws_vpn_connection.v", type: "aws_vpn_connection", name: "v", change: change({ tunnel1_address: "198.51.100.1", tunnel1_preshared_key: "hunter2", tags: { Name: "n", Owner: "hunter2" } }) },
      { address: "aws_db_instance.d", type: "aws_db_instance", name: "d", change: change({ password: "hunter2" }) },
      { address: "azurerm_express_route_circuit.c", type: "azurerm_express_route_circuit", name: "c", change: { actions: ["no-op"], after: { name: "hunter2" } } },
    ],
    configuration: { root_module: { resources: [{ type: "azurerm_subnet", name: "s", expressions: { name: { constant_value: "hunter2" }, subnet_id: { references: ["azurerm_subnet.s.id"] } } }], module_calls: { m: { expressions: { pass: { constant_value: "hunter2" } } } } } },
  };
  const { plan, kept, seen } = stripPlan(doc, reads);
  expect(JSON.stringify(plan)).not.toContain("hunter2");
  expect(JSON.stringify(plan)).toContain("198.51.100.1");
  expect(JSON.stringify(plan)).toContain("azurerm_express_route_circuit.c");
  expect(JSON.stringify(plan)).toContain("azurerm_subnet.s.id");
  expect([kept, seen]).toEqual([1, 3]);
});

// Eight Azure subnets and one VPN connection.
test("the sample plan can be stripped, and anything else is refused in words", () => {
  expect(stripPlan(plan, reads).kept).toBe(9);
  expect(() => stripPlan({ version: 4 }, reads)).toThrow(/not a Terraform plan/);
});
