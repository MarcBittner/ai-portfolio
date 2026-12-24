import { expect, it } from "vitest";
import { check, repair, replay, undo } from "./change";
import { SAMPLE_CHANGES, SAMPLE_FILES } from "./sample";
import { readSite } from "./site";

const { site } = readSite(SAMPLE_FILES);
let seed = 7;
const pick = <T>(from: T[]): T => {
  seed = (seed * 1103515245 + 12345) % 2147483648;
  return from[Math.floor((seed / 2147483648) * from.length)];
};
const LINES = [
  "interface Gi1/0/1", "interface Te1/1/1", "interface Te1/1/2", "interface Te1/0/1", "interface Vlan99", "interface Vlan30", "no interface Vlan40",
  "vlan 50", "no vlan 30", "vlan 60-62", "name X", "no name", "shutdown", "no shutdown", "switchport mode trunk", "switchport mode access", "no switchport mode",
  "switchport access vlan 88", "switchport trunk allowed vlan 30", "switchport trunk allowed vlan add 50", "switchport trunk allowed vlan remove 30",
  "switchport trunk allowed vlan except 31", "no switchport trunk allowed vlan", "switchport trunk native vlan 99", "ip address 10.9.9.9 255.255.255.0",
  "no ip address", "ip pim sparse-mode", "no ip routing", "ip routing", "no ip igmp snooping", "no ip igmp snooping vlan 30", "no ip igmp snooping querier",
  "ip igmp snooping vlan 31 querier", "no mls qos", "mls qos", "mls qos trust dscp", "storm-control multicast level 3", "power inline never", "speed 100",
  "default interface Gi1/0/2", "no ip default-gateway", "junk", "", "exit", "ip", "no", "switchport", "interface", "default interface", "interface range Gi1/0/1 - 3",
  "! switch: core-sw1", "! switch: stage-sw1", "! switch: office-sw1", "core-sw1(config)# no shutdown", "description a, b", "interface range Gi1/0/3 - 1",
];

it("undoes any mix of commands exactly, and never offers a repair that breaks something", () => {
  for (let round = 0; round < 250; round++) {
    const text = ["! switch: " + pick(Object.keys(site.switches)), ...Array.from({ length: 8 }, () => pick(LINES))].join("\n");
    for (const s of [site, { ...site, admin: "" }]) expect(undo(s, replay(s, text).switches).exact, text).toBe(true);
    const change = { ...SAMPLE_CHANGES[1], text };
    const fixed = repair(site, change);
    if (fixed) expect(["go", "hold", "unknown", "empty"]).toContain(check(site, { ...change, text: fixed.text }, 0).verdict);
  }
}, 60_000);
