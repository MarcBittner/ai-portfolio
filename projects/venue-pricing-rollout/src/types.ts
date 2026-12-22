export type Settings = {
  priceColumn: string;
  priceUnit: "dollars" | "cents";
  cancelled: "sold" | "free";
  holds: "price" | "skip";
  promos: "ignore" | "keep";
};

export type Customer = {
  id: string;
  name: string;
  system: string;
  goLive: string;
  floor: number;
  ceiling: number;
  promo: { name: string; day: string; time: string; price: number };
  priceColumns: string[];
  publicPriceColumn: string;
  priceUnit: Settings["priceUnit"];
  rows: Record<string, string>[];
};

export type Slot = {
  id: string;
  starts: string;
  capacity: number;
  sold: number;
  price: number;
  held: boolean;
  cancelled: number;
  promo: boolean;
};

export type Quote = { id: string; starts: string; open: number; was: number; price: number; why: string };
export type Check = { name: string; ok: boolean; detail: string };
export type Plan = { quotes: Quote[]; checks: Check[]; duplicates: number; passed: boolean };

export type CustomerView = {
  id: string;
  name: string;
  system: string;
  goLive: string;
  daysLeft: number;
  status: "Not checked" | "Checks failing" | "Ready" | "Live";
  settings: Settings;
  priceColumns: string[];
  floor: number;
  ceiling: number;
  promo: Customer["promo"];
  columns: string[];
  sample: Record<string, string>[];
  plan: Plan | null;
  log: string[];
};
export type State = { customers: CustomerView[]; playbook: { from: string; settings: Settings } | null };
