import { describe, expect, it } from "vitest";
import { parseConfig, runLine, type Context } from "./ios";

const BASE = `hostname sw
vlan 10
vlan 20
interface GigabitEthernet1/0/1
 switchport mode trunk
 switchport trunk allowed vlan 10,20-22
interface GigabitEthernet1/0/2
 switchport access vlan 10
interface GigabitEthernet1/0/3
end`;

function run(...lines: string[]) {
  const sw = parseConfig(BASE).sw;
  let ctx: Context = { mode: "global" };
  const results = lines.map((line) => {
    const result = runLine(sw, ctx, line);
    ctx = result.ctx;
    return result;
  });
  return { sw, results, kinds: results.map((r) => r.kind) };
}

describe("reading a running config", () => {
  it("reads names, VLAN ranges and defaults", () => {
    const { sw } = parseConfig(BASE);
    expect(sw.name).toBe("sw");
    expect(sw.ports["Gi1/0/1"].allowed).toEqual([10, 20, 21, 22]);
    expect(sw.ports["Gi1/0/3"]).toMatchObject({ mode: "auto", access: 1, allowed: "all", shutdown: false });
    expect(Object.keys(sw.vlans)).toEqual(["1", "10", "20"]);
    expect(sw.snooping).toBe(true);
  });

  it("joins the wrapped VLAN list a long trunk line is printed as", () => {
    const { sw } = parseConfig("hostname a\ninterface Te1/1/1\n switchport trunk allowed vlan 10,20\n switchport trunk allowed vlan add 30-31");
    expect(sw.ports["Te1/1/1"].allowed).toEqual([10, 20, 30, 31]);
  });

  it("lists the lines it did not read, and does not run lines of an unknown block", () => {
    const { sw, unread } = parseConfig("hostname a\nline vty 0 4\n shutdown\n login local\ninterface Gi1/0/1\n ip access-group X in");
    expect(unread.map((u) => u.n)).toEqual([2, 3, 4, 6]);
    expect(sw.ports["Gi1/0/1"].shutdown).toBe(false);
  });

  it("ignores the text of a banner and a certificate", () => {
    const { sw } = parseConfig("hostname a\nbanner motd ^C\ninterface Gi9/9/9\n^C\nvlan 7");
    expect(sw.ports["Gi9/9/9"]).toBeUndefined();
    expect(sw.vlans["7"]).toBe("");
  });
});

describe("what a pasted line does", () => {
  it("replaces the whole list without add, extends it with add", () => {
    expect(run("interface Gi1/0/1", "switchport trunk allowed vlan 50").sw.ports["Gi1/0/1"].allowed).toEqual([50]);
    expect(run("interface Gi1/0/1", "switchport trunk allowed vlan add 50").sw.ports["Gi1/0/1"].allowed).toEqual([10, 20, 21, 22, 50]);
    expect(run("interface Gi1/0/1", "switchport trunk allowed vlan remove 21").sw.ports["Gi1/0/1"].allowed).toEqual([10, 20, 22]);
    expect(run("interface Gi1/0/1", "no switchport trunk allowed vlan").sw.ports["Gi1/0/1"].allowed).toBe("all");
    expect(run("interface Gi1/0/3", "switchport trunk allowed vlan add 50").sw.ports["Gi1/0/3"].allowed).toBe("all");
    const except = run("interface Gi1/0/1", "switchport trunk allowed vlan except 2-4093").sw.ports["Gi1/0/1"].allowed;
    expect(except).toEqual([1, 4094]);
  });

  it("reads the short forms people type", () => {
    const { sw, results } = run("conf t", "int gi1/0/1", "sw tr al vl add 50", "int g1/0/2", "shut");
    expect(sw.ports["Gi1/0/1"].allowed).toContain(50);
    expect(sw.ports["Gi1/0/2"].shutdown).toBe(true);
    expect(results[2].read).toBe("switchport trunk allowed vlan add 50");
  });

  it("applies a line to every port of a range", () => {
    const { sw } = run("interface range Gi1/0/1 - 2 , Gi1/0/3", "shutdown");
    expect(["Gi1/0/1", "Gi1/0/2", "Gi1/0/3"].every((p) => sw.ports[p].shutdown)).toBe(true);
  });

  it("stays on the previous port when the next port name is refused", () => {
    const { sw, kinds } = run("interface Gi1/0/2", "description a", "interface Gi1/0/99", "shutdown");
    expect(kinds).toEqual(["noop", "ok", "refused", "ok"]);
    expect(sw.ports["Gi1/0/2"].shutdown).toBe(true);
  });

  it("creates a missing VLAN when a port is put in it", () => {
    expect(run("interface Gi1/0/2", "switchport access vlan 77").sw.vlans["77"]).toBe("");
  });

  it("refuses bad values and port commands outside a port", () => {
    expect(run("switchport access vlan 10").kinds).toEqual(["refused"]);
    expect(run("vlan 5000", "no vlan 1").kinds).toEqual(["refused", "refused"]);
    expect(run("interface Gi1/0/1", "switchport trunk allowed vlan", "switchport trunk allowed vlan ten").kinds.slice(1)).toEqual(["refused", "refused"]);
  });

  it("says when it cannot judge a line instead of guessing", () => {
    const { kinds, sw } = run("interface Gi1/0/1", "switchport port-security", "no switchport trunk allowed vlan 20", "router ospf 1", "shutdown");
    expect(kinds.slice(1)).toEqual(["unjudged", "unjudged", "unjudged", "unjudged"]);
    expect(sw.ports["Gi1/0/1"].shutdown).toBe(false);
  });

  it("calls a line that changes nothing a no-op", () => {
    expect(run("interface Gi1/0/2", "switchport access vlan 10", "no shutdown").kinds).toEqual(["noop", "noop", "noop"]);
  });

  it("resets a port with default interface", () => {
    expect(run("default interface Gi1/0/2").sw.ports["Gi1/0/2"].access).toBe(1);
  });
});
