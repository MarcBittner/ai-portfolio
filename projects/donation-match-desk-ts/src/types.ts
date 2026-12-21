export const CATEGORIES = ["packaged food", "fresh produce", "apparel", "hygiene", "household", "school supplies"] as const;
export type Category = (typeof CATEGORIES)[number];
export const STATUSES = ["planned", "booked", "picked_up", "delivered"] as const;
export type Status = (typeof STATUSES)[number];

export type Check = { id: string; ok: boolean; text: string };
export type Candidate = {
  charityId: number;
  name: string;
  city: string;
  state: string;
  miles: number;
  freeLbs: number;
  score: number;
  checks: Check[];
  eligible: boolean;
};
