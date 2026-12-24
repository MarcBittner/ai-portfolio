import { describe, expect, it } from "vitest";
import { check, nextWindow, repair, replay, undo } from "./change";
import { health, reach } from "./net";
import { SAMPLE_CHANGES, SAMPLE_FILES } from "./sample";
import { minutes, readSite } from "./site";
import type { Site, SiteFiles } from "./types";

const site = (edit: (f: SiteFiles) => void = () => {}): Site => {
  const files = structuredClone(SAMPLE_FILES);
  edit(files);
  const read = readSite(files);
  expect(read.errors).toEqual([]);
  return read.site;
};
const ticket = (id: string) => SAMPLE_CHANGES.find((c) => c.id === id)!;
const at = minutes("10:40")!;
const down = (s: Site) => health(s).filter((h) => h.level !== "ok").map((h) => h.service);
const after = (s: Site, sw: string, ...lines: string[]) => {
  const result = replay(s, `! switch: ${sw}\n${lines.join("\n")}`);
  return Object.fromEntries(result.after.map((h) => [h.service, h]));
};
// These tests ask what a finished state does, so nobody can be locked out half way.
const onConsole = () => site((f) => (f.admin = ""));

describe("the sample building", () => {
  it("has everything working except the two things the tickets ask for", () => {
    expect(down(site())).toEqual(["Guest Wi-Fi", "New desk printer"]);
  });

  it("follows the podcast across the floor trunk", () => {
    const podcast = health(site()).find((h) => h.service === "Podcast mics")!;
    expect(podcast.hops).toEqual([
      { sw: "office-sw1", vlan: 30, in: "Gi1/0/5", out: "Te1/0/1" },
      { sw: "core-sw1", vlan: 30, in: "Te1/1/2", out: "Gi1/0/11" },
    ]);
  });
});

describe("the trunk line without add", () => {
  const result = replay(site(), ticket("guest-wifi").text);

  it("takes down everything that crosses the office trunk, and nothing on the stage", () => {
    const lost = result.after.filter((h) => h.level === "down").map((h) => h.service);
    expect(lost).toEqual([
      "Stage preview in the meeting room", "Podcast mics", "Front door", "Lobby camera", "Reception internet",
      "Reception file server", "Label printer", "Staff Wi-Fi", "Guest Wi-Fi", "New desk printer",
    ]);
  });

  it("blames the line that did it", () => {
    expect(result.steps.find((s) => s.broke.length)?.n).toBe(3);
  });

  it("cuts off the person typing, so the rest never arrives", () => {
    expect(result.lockout).toMatchObject({ n: 3, sw: "office-sw1" });
    expect(result.steps.filter((s) => s.kind === "lost").map((s) => s.n)).toEqual([5, 6, 7, 8]);
    expect(result.switches["office-sw1"].vlans["50"]).toBeUndefined();
  });

  it("lets the rest arrive from a console cable", () => {
    const result = replay(onConsole(), ticket("guest-wifi").text);
    expect(result.lockout).toBeNull();
    expect(result.switches["office-sw1"].vlans["50"]).toBe("GUEST-WIFI");
  });

  it("is a stop", () => {
    expect(check(site(), ticket("guest-wifi"), at).verdict).toBe("stop");
  });
});

describe("the corrected change", () => {
  const fixed = repair(site(), ticket("guest-wifi"))!;
  const change = { ...ticket("guest-wifi"), text: fixed.text };

  it("adds instead of replacing, and adds the far end the ticket forgot", () => {
    expect(fixed.text).toBe(`! switch: core-sw1
interface TenGigabitEthernet1/1/2
 switchport trunk allowed vlan add 50
! switch: office-sw1
vlan 50
 name GUEST-WIFI
interface GigabitEthernet1/0/20
 switchport trunk allowed vlan add 50
interface Te1/0/1
 switchport trunk allowed vlan add 50
`);
    expect(fixed.notes).toHaveLength(2);
  });

  it("does the job and breaks nothing", () => {
    const after = replay(site(), change.text).after;
    expect(after.filter((h) => h.level !== "ok").map((h) => h.service)).toEqual(["New desk printer"]);
  });

  it("waits: ten minutes between shoots are too few, 13:30 is the first real gap", () => {
    const result = check(site(), change, at);
    expect(result.verdict).toBe("hold");
    expect(result.guard).toEqual(["core-sw1", "office-sw1"]);
    expect(result.need).toEqual({ paste: 5, watch: 5, undo: 10, total: 20 });
    expect(result.window.start).toBe(minutes("13:30"));
    expect(result.window.short).toEqual([{ start: minutes("12:30"), end: minutes("12:40") }]);
    expect(result.window.blocking.map((s) => s.name)).toEqual(["Sketch on the stage", "Podcast recording"]);
  });

  it("may go at 13:30, but not during the pick-ups: its safety net can restart the core switch they run through", () => {
    expect(check(site(), change, minutes("13:30")!).verdict).toBe("go");
    const during = check(site(), change, minutes("15:00")!);
    expect(during.verdict).toBe("hold");
    expect(during.touched).not.toContain("Stage mics");
    expect(during.restarts).toContain("Stage mics");
    expect(during.window.start).toBe(minutes("18:00"));
    expect(check(site(), change, minutes("13:45")!).verdict).toBe("hold");
  });

  it("needs no restart from a console cable, so it may go during the pick-ups", () => {
    const during = check(onConsole(), change, minutes("15:00")!);
    expect(during).toMatchObject({ verdict: "go", guard: [] });
    expect(during.need.total).toBe(15);
  });
});

describe("the failure that comes later", () => {
  it("loses sound across switches 260 seconds after the querier goes", () => {
    const result = replay(site(), ticket("audit").text);
    const mics = result.after.find((h) => h.service === "Stage mics")!;
    expect(mics.level).toBe("down");
    expect(mics.reasons[0]).toMatchObject({ code: "no-querier", delay: 260 });
    expect(result.lockout).toBeNull();
    expect(result.after.find((h) => h.service === "Front door")!.level).toBe("ok");
  });

  it("is fine when another switch asks instead", () => {
    const text = `! switch: stage-sw1\nip igmp snooping querier\n${ticket("audit").text}`;
    expect(replay(site(), text).after.find((h) => h.service === "Podcast mics")!.level).toBe("ok");
  });

  it("does not count a querier that has no address to ask from", () => {
    const s = onConsole();
    const health = after(s, "core-sw1", "no ip igmp snooping querier", "! switch: stage-sw1", "ip igmp snooping querier", "no interface Vlan99");
    expect(health["Stage mics"].reasons[0].code).toBe("no-querier");
  });

  it("keeps the rest of the audit and leaves only that line out", () => {
    const fixed = repair(site(), ticket("audit"))!;
    expect(fixed.text).toContain("! left out: no ip igmp snooping querier");
    expect(fixed.text).toContain("no ip http server");
    expect(check(site(), { ...ticket("audit"), text: fixed.text }, at).verdict).toBe("go");
  });

  it("only warns when sender and receiver share a switch", () => {
    const s = site((f) => {
      f.devices += "Mic B, stage-sw1, Gi1/0/4, 30\n";
      f.configs["stage-sw1"] = f.configs["stage-sw1"].replace("description spare", "switchport access vlan 30");
      f.services += "Stage foldback, audio, Stage mic rack, Mic B, 6\n";
    });
    expect(after(s, "core-sw1", "no ip igmp snooping querier")["Stage foldback"].level).toBe("unreliable");
  });
});

describe("other ways to lose a shoot", () => {
  it("floods a gigabit screen with the camera when snooping is off everywhere: 2600 + 850 on 1000", () => {
    const result = replay(site(), ticket("patchy").text);
    const preview = result.after.find((h) => h.service === "Stage preview in the meeting room")!;
    expect(preview.level).toBe("unreliable");
    expect(preview.reasons[0]).toMatchObject({ code: "overload", sw: "office-sw1", port: "Gi1/0/8" });
    expect(preview.reasons[0].text).toContain("3,450");
    expect(result.after.find((h) => h.service === "Stage mics")!.level).toBe("ok");
    expect(repair(site(), ticket("patchy"))!.empty).toBe(true);
  });

  it("does not carry VLAN 30 over a trunk whose ends disagree on the native VLAN", () => {
    const health = after(onConsole(), "core-sw1", "interface Te1/1/2", "switchport trunk native vlan 30");
    expect(health["Podcast mics"].reasons[0].code).toBe("native-mismatch");
    expect(health["Front door"].level).toBe("ok");
  });

  it("drops the camera when storm control allows 10% of ten gigabit: 2600 is 26%", () => {
    const line = (level: string) => after(site(), "stage-sw1", "interface Te1/1/2", `storm-control multicast level ${level}`);
    expect(line("10")["Stage camera"].reasons[0].code).toBe("storm");
    expect(line("30")["Stage camera"].level).toBe("ok");
    expect(line("bps 1g")["Stage camera"].level).toBe("down");
    expect(line("bps 3g")["Stage camera"].level).toBe("ok");
  });

  it("warns when the switch wipes the priority marks", () => {
    const health = after(site(), "office-sw1", "interface Gi1/0/5", "no mls qos trust dscp");
    expect(health["Podcast mics"]).toMatchObject({ level: "unreliable" });
    expect(health["Podcast mics"].reasons[0].code).toBe("no-priority");
  });

  it("sees a door reader lose power, a deleted gateway and a deleted VLAN", () => {
    expect(after(site(), "office-sw1", "interface Gi1/0/11", "power inline never")["Front door"].reasons[0].code).toBe("no-power");
    expect(after(site(), "core-sw1", "no interface Vlan20")["Label printer"].reasons[0].code).toBe("no-gateway");
    expect(after(site(), "stage-sw1", "no vlan 40")["Stage door"].reasons[0].code).toBe("vlan-missing");
  });

  it("notices a line that lands on the wrong port after a typing mistake", () => {
    const text = "! switch: stage-sw1\ninterface Gi1/0/1\n description mics\ninterface Gi1/0/44\n shutdown";
    const result = check(site(), { ...ticket("audit"), text }, at);
    expect(result.verdict).toBe("stop");
    expect(result.worse.map((w) => w.service)).toEqual(["Stage mics"]);
  });
});

describe("who can still reach the switch", () => {
  it("needs the way back: no default gateway, no answer to another VLAN", () => {
    const s = site();
    expect(reach(s, "office-sw1")).toBeNull();
    s.switches["office-sw1"].gateway = "";
    expect(reach(s, "office-sw1")?.code).toBe("no-gateway");
  });

  it("catches a lockout even when the last line would have repaired it", () => {
    const text = "! switch: core-sw1\ninterface Te1/1/2\n shutdown\n no shutdown";
    const result = replay(site(), text);
    expect(result.lockout?.n).toBe(3);
    expect(result.switches["core-sw1"].ports["Te1/1/2"].shutdown).toBe(true);
  });
});

describe("the verdict", () => {
  it("lets an office port go in while cameras roll", () => {
    expect(check(site(), ticket("printer"), at).verdict).toBe("go");
  });

  it("does not wave through a line it cannot judge", () => {
    const text = `${ticket("printer").text} switchport port-security\n`;
    const result = check(site(), { ...ticket("printer"), text }, at);
    expect(result.verdict).toBe("unknown");
    expect(result.unjudged.map((s) => s.n)).toEqual([7]);
  });

  it("stops a change that is harmless but does not do its job", () => {
    const text = "! switch: office-sw1\ninterface Gi1/0/12\n switchport access vlan 20";
    const result = check(site(), { ...ticket("printer"), text }, at);
    expect(result).toMatchObject({ verdict: "stop", goalMet: false });
    expect(repair(site(), { ...ticket("printer"), text })!.text).toContain(" no shutdown");
  });

  it("accepts a loss somebody meant", () => {
    const change = { ...ticket("printer"), goal: "", text: "! switch: office-sw1\nint gi1/0/3\nshutdown" };
    expect(check(site(), change, at).verdict).toBe("stop");
    expect(check(site(), change, at, ["Label printer"]).verdict).toBe("go");
  });

  it("asks for a switch it knows", () => {
    for (const text of ["vlan 50", "! switch: attic-sw9\nvlan 50"]) {
      expect(check(site(), { ...ticket("audit"), text }, at).verdict).toBe("stop");
    }
    expect(check(site(), { ...ticket("audit"), text: "\n" }, at).verdict).toBe("empty");
  });

  it("gives no green light when no services are listed", () => {
    const s = site((f) => { f.services = ""; f.shoots = ""; });
    const result = check(s, { ...ticket("audit"), text: "! switch: core-sw1\nint te1/1/3\nshutdown" }, at);
    expect(result.verdict).toBe("unknown");
    expect(result.blind[0]).toContain("No services");
  });

  it("gives no green light for a port that carries a setting it cannot read", () => {
    const s = site((f) => {
      f.configs["office-sw1"] = f.configs["office-sw1"].replace(" description spare desk\n", " description spare desk\n channel-group 1 mode active\n");
    });
    const result = check(s, ticket("printer"), at);
    expect(result.verdict).toBe("unknown");
    expect(result.blind[0]).toBe("Gi1/0/12 on office-sw1 has a line this tool does not read: channel-group 1 mode active.");
    expect(check(s, ticket("audit"), at).blind).toEqual([]);
  });

  it("finds no window on a day that has none", () => {
    const shoots = [{ name: "All day", start: 0, end: 1440, uses: ["x"] }];
    expect(nextWindow(shoots, ["x"], 600, 15).start).toBeNull();
    expect(nextWindow(shoots, ["y"], 600, 15).start).toBe(600);
  });
});

describe("the way back", () => {
  it("returns every switch to the start for each corrected ticket and a rough mix", () => {
    const rough = `! switch: office-sw1
no vlan 20
interface range Gi1/0/2 - 3
 switchport mode trunk
 switchport trunk native vlan 10
 switchport trunk allowed vlan 10,20
 storm-control multicast level 5
 power inline never
 speed 100
interface Vlan40
 ip address 10.0.40.9 255.255.255.0
no mls qos
no ip default-gateway
ip igmp snooping vlan 30 querier
! switch: core-sw1
interface Te1/1/1
 no switchport trunk allowed vlan
no interface Vlan20
no ip routing`;
    const texts = [...SAMPLE_CHANGES.map((c) => repair(site(), c)?.text ?? c.text), rough];
    for (const text of texts) {
      const s = onConsole();
      const result = replay(s, text);
      const back = undo(s, result.switches);
      expect(back.exact).toBe(true);
      expect(replay({ ...s, switches: result.switches }, back.text).switches).toEqual(s.switches);
    }
  });

  it("takes out only the VLAN it added", () => {
    const text = repair(site(), ticket("guest-wifi"))!.text;
    const back = undo(site(), replay(site(), text).switches);
    expect(back.text).toContain("switchport trunk allowed vlan remove 50");
    expect(back.reachable).toBe(true);
  });

  it("says when the undo cannot be sent over the network", () => {
    const s = site();
    expect(undo(s, replay(s, ticket("guest-wifi").text).switches).reachable).toBe(false);
  });
});
