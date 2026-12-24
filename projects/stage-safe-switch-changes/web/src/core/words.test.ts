import { describe, expect, it } from "vitest";
import { check, repair, undo } from "./change";
import { runSheet } from "./runsheet";
import { SAMPLE_CHANGES, SAMPLE_FILES } from "./sample";
import { readSite } from "./site";
import { headline } from "./words";

const { site } = readSite(SAMPLE_FILES);
const [wifi, audit, printer, patchy] = SAMPLE_CHANGES;
const title = (change: typeof wifi, now = 640) => headline(check(site, change, now), change);
const fixed = (change: typeof wifi) => ({ ...change, text: repair(site, change)!.text });

describe("the sentence at the top", () => {
  it("says what happens on each ticket", () => {
    expect(title(wifi).title).toBe("Do not paste this. Line 3 takes down 8 services and cuts you off.");
    expect(title(wifi).text).toContain("core-sw1, stage-sw1 and office-sw1");
    expect(title(wifi).text).toContain("the last 4 lines never arrive");
    expect(title(audit).title).toBe("Do not paste this. Stage mics and 3 more would stop.");
    expect(title(audit).text).toContain("4 min 20 s");
    expect(title(printer).title).toBe("Go. This can go in now.");
    expect(title(patchy).title).toContain("Stage preview in the meeting room would break up");
  });

  it("says what is left after the correction", () => {
    expect(title(fixed(wifi)).title).toBe("Right commands, wrong moment. Wait until 13:30.");
    expect(title(fixed(wifi), 810).title).toBe("Go. This can go in now.");
    expect(title(fixed(patchy)).title).toBe("The safe version of this change is not to make it.");
  });

  it("counts only what the cutting line itself takes down", () => {
    const text = "! switch: stage-sw1\nint gi1/0/3\nshutdown\n! switch: office-sw1\nint vlan99\nshutdown\nno shutdown";
    expect(title({ ...audit, text }).title).toBe("Do not paste this. Line 6 cuts you off.");
  });

  it("covers a refused line and an unknown line", () => {
    expect(title({ ...wifi, text: "! switch: core-sw1\nvlan 9999" }).title).toBe("The switch would refuse line 2.");
    expect(title({ ...printer, text: `${printer.text}spanning-tree portfast\n` }).title).toBe("Line 7 needs your own eyes.");
  });
});

describe("the run sheet", () => {
  const sheet = (change: typeof wifi) => {
    const c = check(site, change, 640);
    return runSheet(site, change, c, undo(site, c.switches));
  };

  it("puts a timed restart in front of a change to the trunks", () => {
    const s = sheet(fixed(wifi));
    expect(s.guard).toEqual(["core-sw1", "office-sw1"]);
    expect(s.text).toContain("Start 13:30. Decide by 13:40. Undone by 13:50 at the latest.");
    expect(s.looks).toContainEqual({ sw: "core-sw1", command: "show interfaces Te1/1/2 trunk", expect: "VLANs allowed: 10,20,30,31,40,50,99" });
    expect(s.text).toContain("switchport trunk allowed vlan remove 50");
  });

  it("stops the timed restart after an undo too, or the switch restarts anyway", () => {
    const [good, bad] = sheet(fixed(wifi)).text.split("4. ")[1].split("Not good:");
    expect(good).toContain("reload cancel");
    expect(bad).toContain("reload cancel");
  });

  it("says to enter configuration mode before pasting", () => {
    expect(sheet(printer).text).toContain('"configure terminal"');
  });

  it("keeps the clock right past midnight", () => {
    const c = check(site, printer, 1435);
    expect(runSheet(site, printer, c, undo(site, c.switches)).text).toContain("Start 23:55. Decide by 00:02. Undone by 00:07 at the latest.");
  });

  it("needs none for one desk port", () => {
    const s = sheet(printer);
    expect(s.guard).toEqual([]);
    expect(s.looks).toEqual([{ sw: "office-sw1", command: "show interfaces Gi1/0/12 status", expect: "connected, VLAN 20" }]);
  });
});
