import type { Data, Point } from "./types";

const point = (id: string, on: string, more: Partial<Point> = {}): Point => {
  const state = id.endsWith(".POS");
  return {
    gate: "G1", id, on, what: id, kind: state ? "state" : "analog", low: 0, high: state ? 0 : 1000, unit: state ? "" : "kW",
    result: "pass", field: state ? "closed" : "400", screen: state ? "closed" : "402",
    checkedOn: "2027-01-05", signedBy: "Ann", cosignedBy: "", ...more,
  };
};

/** One gate small enough to work out by hand. Monday 11 January, test on Thursday 14, 9 test hours. */
export function small(): Data {
  return {
    today: "2027-01-11",
    rules: { tolerancePct: 1, recheckMinutes: 60, setupHours: 1, fixHours: 2, traineePace: 0.5, travelDays: 1, travelCost: 1000 },
    gates: [{ id: "G1", name: "Gate one", level: "L4", date: "2027-01-14", crewRate: 1000, mobilise: 5000, noticeDays: 5, lateDay: 2000 }],
    parts: [
      { gate: "G1", id: "GW1", what: "Gateway", lane: "OT", behind: "", address: "10.0.0.1" },
      { gate: "G1", id: "P1", what: "Controller", lane: "PLC", behind: "GW1", address: "10.0.0.2" },
      { gate: "G1", id: "P2", what: "Controller", lane: "PLC", behind: "GW1", address: "10.0.0.3" },
    ],
    points: [
      point("A.KW", "P1"), point("A.POS", "P1"), point("B.KW", "P2"), point("B.POS", "P2"),
      point("X.LUX", "P2", { result: "", field: "", screen: "", checkedOn: "", signedBy: "" }),
    ],
    changes: [],
    tests: [
      { gate: "G1", id: "T1", name: "Room A", hours: 2, after: [], needs: ["A.*"] },
      { gate: "G1", id: "T2", name: "Room B", hours: 3, after: ["T1"], needs: ["B.*"] },
      { gate: "G1", id: "T3", name: "Both", hours: 4, after: ["T2"], needs: ["A.KW"] },
    ],
    people: [
      { id: "Ann", home: "G1", hours: 1, certified: [{ lane: "PLC", since: "" }], training: [], sendTo: "" },
      { id: "Tom", home: "G1", hours: 0, certified: [], training: ["PLC"], sendTo: "" },
    ],
  };
}

export const gatewayReload = { gate: "G1", id: "C1", on: "GW1", madeOn: "2027-01-06", what: "Map reload", touched: ["B.KW"], compare: false };
