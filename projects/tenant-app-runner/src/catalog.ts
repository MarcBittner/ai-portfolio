import { readFileSync } from "node:fs";

export interface AppInfo {
  id: string;
  title: string;
  prompt: string;
  /** requests per second the load run sends at this app */
  traffic: number;
  deployOnly?: boolean;
}

export const NEIGHBOR = "storefront";

export const APPS: AppInfo[] = [
  { id: "report-export", title: "Order report export", prompt: "Add a button that exports all my orders", traffic: 15 },
  { id: "product-search", title: "Product search", prompt: "Add search and reject weird characters", traffic: 10 },
  { id: "webhook-receiver", title: "Payment webhook", prompt: "Receive payment webhooks and check the signature", traffic: 200 },
  { id: "admin-helper", title: "Admin helper", prompt: "Show me what the server is doing", traffic: 0, deployOnly: true },
];

export function source(id: string): string {
  return readFileSync(new URL(`./apps/${id}.mjs`, import.meta.url), "utf8");
}
