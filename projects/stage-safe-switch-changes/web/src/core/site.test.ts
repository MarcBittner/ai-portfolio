import { describe, expect, it } from "vitest";
import { SAMPLE_FILES } from "./sample";
import { clock, minutes, readSite } from "./site";
import type { SiteFiles } from "./types";

const errors = (edit: Partial<SiteFiles>) => readSite({ ...SAMPLE_FILES, ...edit }).errors.map((e) => `${e.file}:${e.line} ${e.text}`);

describe("the reader's own files", () => {
  it("names the file, the line and the mistake", () => {
    expect(errors({ devices: SAMPLE_FILES.devices + "Fax, attic-sw9, Gi1/0/1, 10\n" })).toEqual(["devices:22 no config for switch attic-sw9"]);
    expect(errors({ devices: SAMPLE_FILES.devices + "Fax, core-sw1, Gi1/0/77, 10\n" })).toEqual(["devices:22 core-sw1 has no port Gi1/0/77 in its config"]);
    expect(errors({ shoots: "Late, 23:00, 01:00, Stage mics" })[0]).toContain("shoots:1");
    expect(errors({ shoots: "Talk, 9, 10:00, Stage mics" })[0]).toContain("shoots:1");
    expect(errors({ shoots: "Talk, 09:00, 10:00, Stage lights" })).toEqual(["shoots:1 no service named Stage lights"]);
    expect(errors({ admin: "Nobody" })).toEqual(["admin:1 no device named Nobody"]);
  });

  it("refuses multicast between VLANs, a bad number and a doubled name", () => {
    const one = (line: string) => errors({ services: `${line}\n`, shoots: "" });
    expect(one("X, audio, Stage mic rack, Firewall, 5")[0]).toContain("one VLAN");
    expect(one("X, office, IT desk, Firewall, lots")[0]).toContain("Mbps");
    expect(one("X, radio, IT desk, Firewall, 5")[0]).toContain("kind");
    expect(one("X, office, IT desk, Firewall, 5\nX, office, IT desk, Firewall, 5")[0]).toContain("twice");
  });

  it("refuses the same cable end twice and a config without a name", () => {
    expect(errors({ cabling: SAMPLE_FILES.cabling + "core-sw1 Te1/1/2, stage-sw1 Gi1/0/4\n" })[0]).toContain("cabling:4");
    expect(errors({ configs: { ...SAMPLE_FILES.configs, x: "vlan 10" } })[0]).toContain("hostname");
  });

  it("does not trip over names that JavaScript objects already have", () => {
    expect(errors({ devices: SAMPLE_FILES.devices + "Fax, constructor, Gi1/0/1, 10\n" })).toHaveLength(1);
    expect(errors({ shoots: "Talk, 09:00, 10:00, toString" })).toHaveLength(1);
  });

  it("reads and writes the clock", () => {
    expect(minutes("09:05")).toBe(545);
    expect(minutes("24:01")).toBeNull();
    expect(clock(545)).toBe("09:05");
  });
});
