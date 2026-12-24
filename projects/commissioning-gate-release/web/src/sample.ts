import type { Change, Data, Part, Point, Test } from "./types";

type Def = [suffix: string, what: string, low: number, high: number, unit: string] | [suffix: string, what: string, value: string];

const MSB: Def[] = [["KW", "Real power", 0, 3000, "kW"], ["KVAR", "Reactive power", 0, 1500, "kVAR"], ["AMPS", "Main current", 0, 4000, "A"], ["VOLTS", "Bus voltage", 0, 600, "V"], ["PF", "Power factor", 0, 1, ""], ["MAIN", "Main breaker", "closed"], ["TIE", "Tie breaker", "open"]];
const GEN: Def[] = [["KW", "Generator power", 0, 3000, "kW"], ["HZ", "Frequency", 55, 65, "Hz"], ["VOLTS", "Output voltage", 0, 600, "V"], ["FUEL", "Day tank level", 0, 100, "%"], ["RUN", "Running", "running"], ["FAULT", "Common fault", "normal"], ["AUTO", "In auto", "auto"]];
const ATS: Def[] = [["POS", "Switch position", "normal"], ["SRC1", "Source 1 available", "available"], ["SRC2", "Source 2 available", "available"], ["LOCK", "Transfer inhibit", "off"], ["AMPS", "Load current", 0, 4000, "A"]];
const UPS: Def[] = [["KW", "Output power", 0, 1500, "kW"], ["BATT", "Battery charge", 0, 100, "%"], ["MINS", "Minutes left", 0, 30, "min"], ["TEMP", "Battery temperature", 0, 50, "C"], ["MODE", "Mode", "online"], ["BYP", "Static bypass", "off"]];
const PDU: Def[] = [["KW", "Panel power", 0, 400, "kW"], ["AMPS", "Panel current", 0, 1000, "A"], ["VOLTS", "Output voltage", 0, 480, "V"], ["MAIN", "Main breaker", "closed"]];
const CRAH: Def[] = [["SAT", "Supply air temperature", 40, 100, "F"], ["RAT", "Return air temperature", 40, 120, "F"], ["FAN", "Fan speed", 0, 100, "%"], ["VLV", "Chilled water valve", 0, 100, "%"], ["RUN", "Fan running", "running"], ["LEAK", "Leak rope", "dry"]];
const CDU: Def[] = [["FLOW", "Loop flow", 0, 1500, "l/min"], ["DP", "Loop pressure difference", 0, 400, "kPa"], ["TS", "Supply temperature", 0, 60, "C"], ["TR", "Return temperature", 0, 80, "C"], ["PUMP1", "Pump 1", "running"], ["PUMP2", "Pump 2", "standby"], ["LEAK", "Leak detector", "dry"], ["VLV", "Primary valve", 0, 100, "%"]];
const CH: Def[] = [["CHWS", "Leaving water temperature", 30, 80, "F"], ["CHWR", "Entering water temperature", 30, 90, "F"], ["FLOW", "Evaporator flow", 0, 3000, "gpm"], ["LOAD", "Load", 0, 100, "%"], ["RUN", "Running", "running"], ["ALM", "Common alarm", "normal"]];
const PUMP: Def[] = [["SPD", "Speed", 0, 100, "%"], ["DP", "Pressure difference", 0, 60, "psi"], ["RUN", "Running", "running"]];
const TOWER: Def[] = [["CWS", "Leaving water temperature", 40, 110, "F"], ["FAN", "Fan speed", 0, 100, "%"], ["RUN", "Running", "running"]];

function sheet(gate: string) {
  const points: Point[] = [];
  let n = 0;
  return {
    points,
    add(equip: string, on: string, defs: Def[], checkedOn: string, signedBy: string, cosignedBy = "") {
      for (const def of defs) {
        n++;
        const common = { gate, id: `${equip}.${def[0]}`, on, what: def[1], result: "pass" as const, checkedOn, signedBy, cosignedBy };
        if (def.length === 3) { points.push({ ...common, kind: "state", low: 0, high: 0, unit: "", field: def[2], screen: def[2] }); continue; }
        const [, , low, high, unit] = def, span = high - low;
        const round = (x: number) => String(+x.toFixed(span <= 10 ? 2 : 1));
        const field = low + span * (0.35 + ((n * 37) % 41) / 100);
        points.push({ ...common, kind: "analog", low, high, unit, field: round(field), screen: round(field + span * 0.001 * ((n % 7) - 3)) });
      }
    },
    set(id: string, more: Partial<Point>) { Object.assign(points.find((p) => p.id === id)!, more); },
  };
}
const unchecked: Partial<Point> = { result: "", field: "", screen: "", checkedOn: "", signedBy: "", cosignedBy: "" };

function electrical() {
  const gate = "CEDAR", s = sheet(gate);
  const parts: Part[] = [
    { gate, id: "SCADA-1", what: "Power monitoring server", lane: "PLC", behind: "", address: "10.20.0.10" },
    { gate, id: "GW-2A", what: "Meter gateway, room 2A", lane: "OT", behind: "SCADA-1", address: "10.20.4.11" },
    { gate, id: "GW-2B", what: "Meter gateway, room 2B", lane: "OT", behind: "SCADA-1", address: "10.20.4.12" },
  ];
  for (const r of ["2A", "2B"]) {
    const by = r === "2A" ? "Ines" : "Marcus", on = r === "2A" ? "2027-01-05" : "2027-01-06";
    parts.push(
      { gate, id: `PLC-${r}`, what: `Switchgear controller, room ${r}`, lane: "PLC", behind: `GW-${r}`, address: `10.20.5.${r === "2A" ? 21 : 22}` },
      { gate, id: `MTR-${r}`, what: `Panel meters, room ${r}`, lane: "PLC", behind: `GW-${r}`, address: `10.20.5.${r === "2A" ? 31 : 32}` });
    s.add(`MSB-${r}`, `PLC-${r}`, MSB, on, by);
    s.add(`GEN-${r}`, `PLC-${r}`, GEN, on, by);
    s.add(`ATS-${r}`, `PLC-${r}`, ATS, on, by);
    s.add(`UPS-${r}`, `PLC-${r}`, UPS, on, by);
    for (let i = 1; i <= 10; i++) s.add(`PDU-${r}${i}`, `MTR-${r}`, PDU, on, by);
  }
  s.add("ROOM-2A", "PLC-2A", [["TEMP", "Room temperature", 40, 120, "F"], ["DOOR", "Door contact", "closed"]], "2027-01-05", "Ines");
  s.set("ROOM-2A.DOOR", unchecked);
  s.set("PDU-2B10.VOLTS", unchecked);
  const t = (id: string, name: string, hours: number, after: string[], needs: string[]): Test => ({ gate, id, name, hours, after, needs });
  const tests = [
    t("T01", "Steady state on utility, room 2A", 1, [], ["MSB-2A.*", "PDU-2A*"]),
    t("T02", "Utility loss, room 2A: generator starts", 2, ["T01"], ["GEN-2A.*", "MSB-2A.MAIN"]),
    t("T03", "Transfer and return, room 2A", 2, ["T02"], ["ATS-2A.*"]),
    t("T04", "UPS on battery, room 2A", 2, ["T01"], ["UPS-2A.*"]),
    t("T05", "Steady state on utility, room 2B", 1, [], ["MSB-2B.*", "PDU-2B*"]),
    t("T06", "Utility loss, room 2B: generator starts", 2, ["T05"], ["GEN-2B.*", "MSB-2B.MAIN"]),
    t("T07", "Transfer and return, room 2B", 2, ["T06"], ["ATS-2B.*"]),
    t("T08", "UPS on battery, room 2B", 2, ["T05"], ["UPS-2B.*"]),
    t("T09", "Room 2A lost, 2B carries the hall", 3, ["T03", "T07", "T08"], ["MSB-2B.*", "UPS-2B.KW"]),
    t("T10", "Both utilities lost at full load", 4, ["T04", "T09"], ["GEN-*", "ATS-*"]),
  ];
  const changes: Change[] = [
    { gate, id: "CR-103", on: "PLC-2A", madeOn: "2027-01-04", what: "Generator start delay set to 10 s", touched: ["GEN-2A.RUN"], compare: false },
    { gate, id: "CR-118", on: "GW-2B", madeOn: "2027-01-08", what: "Register map loaded again to add two panel meters", touched: ["PDU-2B7.KW", "PDU-2B8.KW"], compare: false },
  ];
  return { parts, points: s.points, tests, changes };
}

function airSide() {
  const gate = "FLINT", s = sheet(gate);
  const parts: Part[] = [{ gate, id: "JACE-3", what: "Site supervisor, hall 3", lane: "DDC", behind: "", address: "BACnet 300001" }];
  for (let i = 1; i <= 8; i++) {
    parts.push({ gate, id: `DDC-3${i}`, what: `Air handler controller ${i}`, lane: "DDC", behind: "JACE-3", address: `BACnet 30010${i}` });
    s.add(`CRAH-${i}`, `DDC-3${i}`, CRAH, "2027-01-07", "Dana");
  }
  parts.push({ gate, id: "DDC-39", what: "House services controller", lane: "DDC", behind: "JACE-3", address: "BACnet 300109" });
  for (const r of ["LOBBY", "STORES", "DOCK"]) {
    s.add(r, "DDC-39", [["TEMP", "Room temperature", 40, 100, "F"], ["LIGHT", "Lighting relay", "on"], ["DOOR", "Door contact", "closed"]], "2027-01-07", "Dana");
    for (const x of ["TEMP", "LIGHT", "DOOR"]) s.set(`${r}.${x}`, unchecked);
  }
  const tests: Test[] = [
    { gate, id: "T01", name: "Each unit holds its supply temperature", hours: 4, after: [], needs: ["CRAH-*"] },
    { gate, id: "T02", name: "One unit fails, the rest speed up", hours: 3, after: ["T01"], needs: ["CRAH-*"] },
    { gate, id: "T03", name: "Leak alarm reaches the operator", hours: 1, after: [], needs: ["CRAH-1.LEAK", "CRAH-8.LEAK"] },
    { gate, id: "T04", name: "Controller loses power and comes back", hours: 2, after: ["T02"], needs: ["CRAH-1.*", "CRAH-2.*"] },
  ];
  return { parts, points: s.points, tests, changes: [] as Change[] };
}

function chilledWater() {
  const gate = "SALT", s = sheet(gate);
  const parts: Part[] = [{ gate, id: "JACE-P", what: "Plant supervisor", lane: "DDC", behind: "", address: "BACnet 402000" }];
  for (let i = 1; i <= 3; i++) {
    parts.push({ gate, id: `DDC-CH${i}`, what: `Chiller ${i} controller`, lane: "DDC", behind: "JACE-P", address: `BACnet 40201${i === 3 ? 2 : i}` });
    s.add(`CH-${i}`, `DDC-CH${i}`, CH, "2027-01-06", "Theo");
    s.add(`CHWP-${i}`, `DDC-CH${i}`, PUMP, "2027-01-06", "Theo");
    s.add(`CT-${i}`, `DDC-CH${i}`, TOWER, "2027-01-06", "Theo");
  }
  s.set("CT-1.CWS", { screen: "8.1", field: "81" });
  const tests: Test[] = [
    { gate, id: "T01", name: "Chiller 1 leads and loads", hours: 3, after: [], needs: ["CH-1.*", "CHWP-1.*"] },
    { gate, id: "T02", name: "Chiller 2 is called as lag", hours: 2, after: ["T01"], needs: ["CH-2.*", "CHWP-2.*"] },
    { gate, id: "T03", name: "Lead chiller fails, standby starts", hours: 3, after: ["T02"], needs: ["CH-*", "CHWP-*"] },
    { gate, id: "T04", name: "Tower fans follow the load", hours: 2, after: ["T01"], needs: ["CT-*"] },
  ];
  return { parts, points: s.points, tests, changes: [] as Change[] };
}

function liquidCooling() {
  const gate = "JUNIPER", s = sheet(gate);
  const parts: Part[] = [{ gate, id: "PLC-LC", what: "Loop supervisor", lane: "LIQUID", behind: "", address: "10.40.0.10" }];
  for (let i = 1; i <= 8; i++) {
    parts.push({ gate, id: `CDU-${i}C`, what: `Cooling unit ${i} controller`, lane: "LIQUID", behind: "PLC-LC", address: `10.40.2.${10 + i}` });
    s.add(`CDU-${i}`, `CDU-${i}C`, CDU, i > 2 ? "2027-01-08" : "2027-01-07", "Priya", i > 2 ? "" : "Owen");
  }
  s.set("CDU-1.FLOW", { field: "0", screen: "0" });
  s.set("CDU-2.FLOW", { field: "0", screen: "0" });
  s.set("CDU-1.DP", { result: "fail", field: "180", screen: "" });
  const tests: Test[] = [
    { gate, id: "T01", name: "Each unit holds flow and supply temperature", hours: 4, after: [], needs: ["CDU-*"] },
    { gate, id: "T02", name: "Lead pump trips, standby takes over", hours: 3, after: ["T01"], needs: ["CDU-*"] },
    { gate, id: "T03", name: "Leak in one row: valves close, alarm sent", hours: 2, after: [], needs: ["CDU-1.LEAK", "CDU-1.VLV", "CDU-2.LEAK", "CDU-2.VLV"] },
    { gate, id: "T04", name: "Load step from 20 to 100%", hours: 5, after: ["T02"], needs: ["CDU-*"] },
  ];
  return { parts, points: s.points, tests, changes: [] as Change[] };
}

export function sample(): Data {
  const all = [airSide(), electrical(), liquidCooling(), chilledWater()];
  const since = "2025-02-01";
  return {
    today: "2027-01-11",
    rules: { tolerancePct: 1, recheckMinutes: 45, setupHours: 2, fixHours: 4, traineePace: 0.5, travelDays: 1, travelCost: 1800 },
    gates: [
      { id: "FLINT", name: "Flint Creek, hall 3 air side", level: "L4", date: "2027-01-13", crewRate: 900, mobilise: 14000, noticeDays: 5, lateDay: 18000 },
      { id: "CEDAR", name: "Cedar Ridge, electrical rooms 2A and 2B", level: "L5", date: "2027-01-14", crewRate: 2400, mobilise: 38000, noticeDays: 5, lateDay: 45000 },
      { id: "JUNIPER", name: "Juniper Flats, liquid cooling loop 1", level: "L4", date: "2027-01-15", crewRate: 1300, mobilise: 22000, noticeDays: 5, lateDay: 30000 },
      { id: "SALT", name: "Saltmarsh, chilled water plant", level: "L4", date: "2027-01-19", crewRate: 1100, mobilise: 16000, noticeDays: 5, lateDay: 20000 },
    ],
    parts: all.flatMap((x) => x.parts), points: all.flatMap((x) => x.points),
    changes: all.flatMap((x) => x.changes), tests: all.flatMap((x) => x.tests),
    people: [
      { id: "Manager", home: "", hours: 4, certified: ["PLC", "DDC", "OT", "LIQUID"].map((lane) => ({ lane, since: "" })), training: [], sendTo: "" },
      { id: "Dana", home: "FLINT", hours: 8, certified: [{ lane: "DDC", since }, { lane: "PLC", since }], training: [], sendTo: "" },
      { id: "Ines", home: "CEDAR", hours: 8, certified: [{ lane: "PLC", since }], training: ["OT"], sendTo: "" },
      { id: "Marcus", home: "CEDAR", hours: 8, certified: [{ lane: "PLC", since }], training: ["LIQUID"], sendTo: "" },
      { id: "Theo", home: "SALT", hours: 8, certified: [{ lane: "DDC", since }], training: ["OT", "PLC"], sendTo: "" },
      { id: "Lena", home: "SALT", hours: 8, certified: [{ lane: "OT", since }], training: ["PLC"], sendTo: "" },
      { id: "Owen", home: "JUNIPER", hours: 8, certified: [{ lane: "LIQUID", since }], training: ["OT"], sendTo: "" },
      { id: "Priya", home: "JUNIPER", hours: 8, certified: [], training: ["LIQUID", "PLC"], sendTo: "" },
    ],
  };
}

/** The before/after report the sample's integrator would send for CR-118. It shows more than the record named. */
export const sampleCompare = `Program compare: GW-2B
before 2027-01-07 18:02   after 2027-01-08 09:40
~ PDU-2B7.KW     register 40121 -> 40161
~ PDU-2B8.KW     register 40125 -> 40165
~ UPS-2B.KW      register 40201 -> 40241
~ UPS-2B.BATT    register 40203 -> 40243
~ ATS-2B.POS     register 40301 -> 40341
5 tags changed
`;
