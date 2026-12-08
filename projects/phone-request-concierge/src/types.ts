export type Ask = (system: string, user: string, maxTokens?: number) => Promise<{ text: string; tier: string; label: string }>;
export type Service = "ride" | "meal" | "medication" | "grocery" | "home";
export const SERVICES: Service[] = ["ride", "meal", "medication", "grocery", "home"];
export type Field = "service" | "when" | "place" | "dest";
export type Source = "rules" | "model";

export interface Extraction {
  service?: Service;
  when?: string;
  place?: string;
  dest?: string;
  needs: string[];
  emergency: boolean;
  sources: Partial<Record<Field, Source>>;
}

export interface Attempt { provider: string; ok: boolean; atMin: number; skipped?: "circuit-open" }
export type Outcome = "assigned" | "escalated";
export interface Dispatch { outcome: Outcome; provider?: string; attempts: Attempt[]; reason?: string }
