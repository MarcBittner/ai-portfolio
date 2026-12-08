export type Ask = (system: string, user: string, maxTokens?: number) => Promise<{ text: string; tier: string; label: string }>;

export type FactKey = "stakeholder" | "metric" | "target" | "constraint" | "deadline";
export const FACTS: FactKey[] = ["stakeholder", "metric", "target", "constraint", "deadline"];

export interface Job { id: string; minute: number; equipment: "van" | "truck" | "flatbed"; x: number; y: number }
export interface Driver { id: string; equipment: "van" | "truck" | "flatbed"; x: number; y: number }
export interface Assignment { jobId: string; driverId: string; waitMin: number; deadheadMi: number }
export interface Metrics { n: number; assigned: number; unassigned: number; p50: number; p90: number; deadheadMi: number }
