export type Hazard = "flood" | "storm";
export type Ring = [number, number][];
export type Status = "normal" | "action" | "flood";

export interface Gauge {
  id: string;
  name: string;
  action_ft: number;
  flood_ft: number;
  stage: number;
  status: Status;
  series: { time: string; stage: number; rain: number }[];
  geom: { coordinates: [number, number] };
}

export interface Warning {
  id: number;
  hazard: Hazard;
  status: "active" | "expired" | "cancelled";
  ring: Ring;
  issued: string;
  expires: string;
  people: number;
  sites: number;
  counties: string[];
}

export interface State {
  time: string;
  step: number;
  last_step: number;
  counties: { name: string; population: number; geom: { coordinates: Ring[] } }[];
  river: { name: string; geom: { coordinates: Ring } };
  sites: { name: string; kind: string; geom: { coordinates: [number, number] } }[];
  gauges: Gauge[];
  cell: { gust_mph: number; heading_deg: number; speed_mph: number; lon: number; lat: number };
  warnings: Warning[];
  rejected: { time: string; source: string; reason: string }[];
}

export interface Impact {
  km2: number;
  people: number;
  counties: { name: string; share: number; people: number }[];
  sites: { name: string; kind: string; arrives_min: number | null }[];
  gauges: string[];
}
