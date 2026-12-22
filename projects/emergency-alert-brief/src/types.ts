export type Source = "vehicle" | "watch" | "panic button" | "building sensor" | "text to 911";
export type Field = "type" | "people" | "injury" | "hazard" | "access";

export interface Alert {
  id: string;
  source: Source;
  at: string;
  lat: number;
  lon: number;
  accuracyM: number;
  address?: string;
  device: Partial<Record<Field, string>>;
  note: string;
}

export interface Fact {
  field: Field;
  value: string;
  quote: string;
  alertId: string;
  by: "device" | "rules" | "model";
}

export interface Proposal {
  field: string;
  value: string;
  quote: string;
  alertId: string;
}

export interface Blocked extends Proposal {
  reason: string;
}

export interface Incident {
  id: string;
  alerts: Alert[];
  type: string;
  location: { address: string; lat: number; lon: number; accuracyM: number; from: string };
  facts: Fact[];
  send: string[];
  ask: string[];
  priority: 1 | 2 | 3;
}
