export interface Rules {
  tolerancePct: number; recheckMinutes: number; setupHours: number; fixHours: number;
  traineePace: number; travelDays: number; travelCost: number;
}
export interface Gate {
  id: string; name: string; level: string; date: string;
  crewRate: number; mobilise: number; noticeDays: number; lateDay: number;
}
/** A controller, gateway or server. `behind` is the next part on the way to the operator's screen. */
export interface Part { gate: string; id: string; what: string; lane: string; behind: string; address: string }
export type Kind = "analog" | "state";
export type Result = "pass" | "fail" | "";
export interface Point {
  gate: string; id: string; on: string; what: string; kind: Kind; low: number; high: number; unit: string;
  result: Result; field: string; screen: string; checkedOn: string; signedBy: string; cosignedBy: string;
}
export interface Change { gate: string; id: string; on: string; madeOn: string; what: string; touched: string[]; compare: boolean }
export interface Test { gate: string; id: string; name: string; hours: number; after: string[]; needs: string[] }
export interface Certificate { lane: string; since: string }
export interface Person {
  id: string; home: string; hours: number; certified: Certificate[]; training: string[]; sendTo: string;
}
export interface Data {
  today: string; rules: Rules; gates: Gate[]; parts: Part[]; points: Point[]; changes: Change[]; tests: Test[]; people: Person[];
}
