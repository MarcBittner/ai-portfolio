import { describe, expect, it } from "vitest";
import { DAY, dashboard, decide } from "./engine";
import { COLUMNS, endOf, note, parseLog, pts, stageOf, stages, toCsv, why } from "./io";
import { sample } from "./sample";

const NOW = Date.UTC(2026, 2, 9, 6);
const list = sample(NOW).map((x) => ({ x, d: decide(x.log, x.plan, NOW) }));
const get = (id: string) => list.find(({ x }) => x.id === id)!;

describe("the sample week", () => {
  it("fools the dashboard in more than one way", () => {
    expect(list.map(({ x, d }) => [x.id, d.dashboard.says, d.call, d.reason])).toEqual([
      ["RS", "ship", "stop", "delayed"], ["OC", "ship", "repair", "split"], ["SW", "ship", "part", "gain"], ["OQ", "ship", "wait", "open"], ["LB", "nothing", "stop", "tooslow"]]);
    expect(get("SW").d.keepOut).toEqual(["Cedar"]);
  });
  it("ships the outage check after a press on 'Leave out app version 6.2'", () => {
    const { x, d } = get("OC");
    expect(d.culprit).toEqual({ field: "app", value: "6.2" });
    expect(decide(x.log, { ...x.plan, leaveOut: [d.culprit!] }, NOW).call).toBe("ship");
  });
  it("lets the restart through when nobody waits for the second call", () => {
    const { x } = get("RS");
    expect(decide(x.log, { ...x.plan, window: 1 }, NOW).call).toBe("ship");
  });
  it("gives the same calls whatever day it is opened", () => {
    for (const shift of [1, 33, 200, 366]) {
      const now = NOW + shift * DAY;
      expect(sample(now).map((x) => decide(x.log, x.plan, now).call)).toEqual(list.map(({ d }) => d.call));
    }
  });
});

describe("a pasted log", () => {
  it("survives a round trip and gives the same call", () => {
    const { x, d } = get("SW"), log = parseLog(toCsv(x.log));
    expect(log).toEqual(x.log);
    expect(decide(log, x.plan, NOW).judged.range).toEqual(d.judged.range);
    expect(dashboard(log)).toEqual(d.dashboard);
  });
  it("reads quotes, other column orders and other words for the versions", () => {
    const [s] = parseLog('arm,home,started,said_fixed,called,provider\r\ncontrol,"a, 1",2026-03-01 10:00,TRUE,2026-03-02T09:30:00+01:00,"North ""N"""\r\n');
    expect(s).toMatchObject({ home: "a, 1", arm: "old", saidFixed: true, provider: 'North "N"', app: "any", technician: null });
    expect(s.called).toBe(Date.UTC(2026, 2, 2, 8, 30));
  });
  it.each([
    ["", /empty/], ["hello", /Missing: home, arm/], [COLUMNS, /no session/],
    [`${COLUMNS}\nh,P,1,new,2026-02-30,yes,,`, /Line 2: started "2026-02-30" is no date/],
    [`${COLUMNS}\nh,P,1,new,2026-02-03,yes,2026-02-01,`, /Line 2: called is before started/],
    [`${COLUMNS}\n\nh,P,1,blue,2026-02-03,yes,,`, /Line 3: arm "blue"/],
    [`${COLUMNS}\nh,P,1,new,2026-02-03,maybe,,`, /neither yes nor no/], [`${COLUMNS}\n"h,P`, /Line 2: a quote/],
  ])("names the line it cannot read: %j", (text, message) => expect(() => parseLog(text)).toThrow(message));
  it("ends with the last event, not with the last session", () => {
    expect(endOf(parseLog(`${COLUMNS}\nh,P,1,new,2026-02-03,yes,2026-02-09,`))).toBe(Date.UTC(2026, 1, 9));
  });
});

describe("words and lines", () => {
  it("writes a reason without holes for each call", () => {
    for (const { x, d } of list) expect(why(d, x.plan)).not.toMatch(/NaN|undefined|Infinity/);
    expect(note(list, [])).toContain("## Stop: Restart the router first");
  });
  it("explains the false win by the homes that tapped and came back", () => {
    const { x, d } = get("RS"), n = d.judged.arms.new;
    expect(why(d, x.plan)).toContain(`Of the homes that tapped "fixed", ${(((n.said - n.fixed) / n.said) * 100).toFixed(1)}%`);
  });
  it("gives the range of the providers that ship, not of all", () => {
    const { x, d } = get("SW");
    expect(d.rest!.range.low).toBeGreaterThan(d.judged.range.low);
    expect(why(d, x.plan)).toContain(pts(d.rest!.range.low));
  });
  it("says so when every home is left out", () => {
    const { x } = get("LB"), plan = { ...x.plan, leaveOut: [{ field: "provider" as const, value: "Birch" }] };
    expect(why(decide(x.log, plan, NOW), plan)).toContain("Every home is left out");
  });
  it("frees only people who work on nothing else", () => {
    expect(note(list, [])).toContain("Free for the next item: Ines, Tomas.");
  });
  it("sets a stricter share for bigger stages", () => {
    const s = stages({ ...get("SW").d.judged, perDay: 400 }).stages;
    expect(s.map((x) => x.homes)).toEqual([80, 400, 800]);
    expect(s[0].line / 80).toBeGreaterThan(s[2].line / 800);
    expect(s[0].catches).toBeGreaterThan(s[2].catches);
  });
  it("says when a stage is too small to raise an alarm", () => expect(stageOf(2, 0.4, 0.1)).toMatchObject({ line: 3, catches: 1 }));
});
