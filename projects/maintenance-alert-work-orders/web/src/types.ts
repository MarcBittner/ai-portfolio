export interface Machine { id: string; name: string; area: string; alert: boolean; change: number[]; now: number[] }
export interface Board {
  version: string;
  versions: Record<string, string>;
  modes: Record<string, string>;
  machines: Machine[];
  monitoring: { version: string; drafts: number; approved: number; rejected: number; median_ms: number }[];
  corrections: number;
}
export interface Reading { hour: number; vibration: number; temperature: number; current: number }
export interface Order {
  title: string; priority: string; failure_mode: string; confidence: number; summary: string;
  steps: string[]; parts: string[]; hours: number; cites: string[]; written_by: string; check: string;
}
export interface Past { id: string; title: string; notes: string }
export interface Draft { id: number; version: string; order: Order; found: Past[] }
export interface Gate {
  production: string; candidate: string; cases: number; passed: boolean;
  rows: { name: string; production: number; candidate: number; percent: boolean; passed: boolean; limit?: number }[];
}
