export type SystemId = "database" | "cloud" | "admin" | "payments";

export interface Permission {
  id: string;
  system: SystemId;
  label: string;
  impact: 1 | 2 | 3 | 4 | 5;
}

export interface Person {
  id: string;
  name: string;
  role: string;
  left?: number;
  shared?: boolean;
}

export interface Event {
  day: number;
  hour: number;
  person: string;
  perm: string;
  what: string;
  rows?: number;
  ticket?: string;
}

export interface World {
  systems: { id: SystemId; label: string }[];
  permissions: Permission[];
  people: Person[];
  grants: Record<string, string[]>;
  events: Event[];
}
