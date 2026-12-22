export type Appointment = {
  id: number; client: string; pet: string; service: string; staff: string; resource: string;
  starts: string; label: string; cents: number; status: string; payment_id: number | null; payment: string | null;
};
export type Payment = {
  id: number; client: string; cents: number; status: string; risk: number; reasons: string[]; card_label: string;
};
export type Client = { id: number; name: string; pet: string };
export type Service = { id: number; name: string; minutes: number; cents: number };
export type Home = {
  today: string; today_label: string; to_collect: number; needs_look: number; waiting: number;
  appointments: Appointment[]; payments: Payment[]; clients: Client[]; services: Service[];
  money: { you: number; held: number; fee: number; advance: number; balanced: boolean };
  cards: Record<string, string>;
};
export type Slot = { starts: string; label: string; cents: number; why: string[]; staff: string; resource: string };
export type Result = { label: string; state: string; note: string; cents?: number; staff?: string; resource?: string };
export type Offer = {
  offer: number; fee: number; holdback_pct: number; note: string;
  checks: { label: string; value: string; ok: boolean }[];
  taken: { cents: number; owed: number; repaid: number; holdback_pct: number } | null;
};
export type Thread = {
  client: Client;
  messages: { id: number; sender: string; body: string }[];
  proposal: { intent: string; draft: string; button: string; action: unknown } | null;
};
export type Automation = {
  key: string; sentence: string; enabled: boolean; manual: boolean;
  preview: { key: string; client: string; body: string }[];
};
