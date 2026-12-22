export type Scenario = "bad-release" | "provider-timeout";
export type Release = "2.14" | "2.15";
export type Provider = "Northbank Pay" | "Harbor Pay";
export type Status = "confirmed" | "failed" | "unknown";

export interface Booking {
  id: string;
  kind: "Event tickets" | "Hotel stay" | "Tour";
  title: string;
  travellers: number;
  provider: Provider;
  release: Release;
  totalCents: number;
  status: Status;
  error: string | null;
  attempts: number;
}

export interface Health {
  bookings: number;
  confirmed: number;
  successPct: number;
  targetPct: number;
  stuckCents: number;
  doubleCharges: number;
  paidNotConfirmed: number;
}

export interface Candidate {
  id: string;
  label: string;
  explains: number;
  failures: number;
  failureRatePct: number;
  restRatePct: number;
  holds: boolean;
}

export interface Fix {
  id: "rollback" | "reroute";
  label: string;
}

export interface Analysis {
  candidates: Candidate[];
  cause: Candidate | null;
  fix: Fix | null;
}

export interface Proof {
  booking: string;
  runs: { label: string; passed: boolean; detail: string }[];
}

export interface State {
  scenario: Scenario;
  release: Release;
  route: Provider | "split";
  health: Health;
  stuck: Booking[];
  log: string[];
}
