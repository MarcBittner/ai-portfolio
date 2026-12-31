export type ClientId = 'gym' | 'spa';
export type Field = 'id' | 'name' | 'email' | 'phone' | 'joined' | 'plan' | 'sms' | 'mail';
export const FIELDS: Field[] = ['id', 'name', 'email', 'phone', 'joined', 'plan', 'sms', 'mail'];
export type Plan = { code: string; label: string; fee: number };
export type Settings = {
  business: string;
  person: string;
  booking: string;
  tone: 'friendly' | 'formal';
  open: number;
  close: number;
  sunday: boolean;
  refundLimit: number;
  freezeMax: number;
  columns: Record<Field, string>;
  plans: Plan[];
};
export type Member = {
  row: number; ids: string[]; name: string; email: string; phone: string; joined: string;
  plan: string; sms: boolean; mail: boolean;
};
export type Verdict = 'pass' | 'stop' | 'wait';
export type Step = {
  state: string;
  tool?: string;
  args?: Record<string, unknown>;
  result?: string;
  passage?: { id: string; title: string; text: string };
  guard?: { name: string; verdict: Verdict; why: string };
  cache?: 'hit' | 'miss';
  reply?: string;
  approval?: number;
};
