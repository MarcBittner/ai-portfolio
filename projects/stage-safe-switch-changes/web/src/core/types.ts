export interface Port {
  shutdown: boolean;
  desc: string;
  mode: "auto" | "access" | "trunk";
  nonegotiate: boolean;
  access: number;
  native: number;
  allowed: "all" | number[];
  trustDscp: boolean;
  eee: boolean;
  stormMulticast: string;
  poeOff: boolean;
  speed: number;
  ip: string;
  pim: boolean;
}

export interface Switch {
  name: string;
  vlans: Record<string, string>;
  ports: Record<string, Port>;
  routing: boolean;
  gateway: string;
  snooping: boolean;
  snoopingOff: number[];
  querier: boolean;
  querierVlans: number[];
  querierAddress: string;
  mlsQos: boolean;
  http: boolean;
}

export type Switches = Record<string, Switch>;

export interface End {
  sw: string;
  port: string;
}
export interface Link {
  a: End;
  b: End;
}
export interface Device extends End {
  name: string;
  vlan: number;
  poe: boolean;
}
export type Kind = "audio" | "video" | "office";
export interface Service {
  name: string;
  kind: Kind;
  from: string;
  to: string[];
  mbps: number;
}
export interface Shoot {
  name: string;
  start: number;
  end: number;
  uses: string[];
}

export interface Site {
  switches: Switches;
  /** Per switch and port, the first config line that changes what the port does but is not modelled. */
  opaque: Record<string, Record<string, string>>;
  links: Link[];
  devices: Device[];
  services: Service[];
  shoots: Shoot[];
  admin: string;
}

export interface SiteFiles {
  configs: Record<string, string>;
  cabling: string;
  devices: string;
  services: string;
  shoots: string;
  admin: string;
}

export interface Change {
  id: string;
  title: string;
  ask: string;
  goal: string;
  text: string;
}

export type Level = "ok" | "unreliable" | "down";

export type ReasonCode =
  | "port-missing"
  | "port-shut"
  | "no-power"
  | "wrong-vlan"
  | "vlan-missing"
  | "not-allowed"
  | "native-mismatch"
  | "no-cable"
  | "no-gateway"
  | "no-querier"
  | "overload"
  | "storm"
  | "no-priority"
  | "eee"
  | "no-address";

export interface Reason {
  code: ReasonCode;
  text: string;
  level: Level;
  delay: number;
  sw?: string;
  port?: string;
  vlan?: number;
}

export interface Hop {
  sw: string;
  vlan: number;
  in: string;
  out: string;
}
export interface Health {
  service: string;
  level: Level;
  reasons: Reason[];
  hops: Hop[];
}
