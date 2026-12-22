export const CHANNELS = ["email", "app", "assistant", "publisher"] as const;
export type Channel = (typeof CHANNELS)[number];
export const CHANNEL_LABEL: Record<Channel, string> = {
  email: "Email",
  app: "Shopper app",
  assistant: "AI shopping assistant",
  publisher: "Publisher partner",
};

export const CATEGORIES = ["Bedding", "Bath", "Sleepwear"] as const;
export type Category = (typeof CATEGORIES)[number];

export interface CampaignInput {
  category: Category;
  minScore: number;
  discountPct: number;
  budgetUsd: number;
  holdoutPct: number;
  channels: Channel[];
}

export interface Candidate {
  shopperId: number;
  name: string;
  score: number;
  topProduct: string;
  priceUsd: number;
  optedIn: Channel[];
  daysSincePurchase: number | null;
}

export interface Member {
  shopperId: number;
  name: string;
  score: number;
  topProduct: string;
  priceUsd: number;
  channel: Channel;
  arm: "offer" | "holdout";
}

export interface Forecast {
  inCategory: number;
  excluded: { belowScore: number; boughtRecently: number; noChannel: number; overBudget: number };
  offered: number;
  held: number;
  expectedOrders: number;
  expectedDiscountUsd: number;
}

export interface Arm {
  shoppers: number;
  orders: number;
  revenueUsd: number;
}

export interface Report {
  offer: Arm;
  holdout: Arm;
  discountUsd: number;
  extraOrders: number;
  extraRevenueUsd: number;
  costPerExtraOrderUsd: number | null;
  byChannel: { channel: Channel; shoppers: number; orders: number }[];
  verdict: string;
}
