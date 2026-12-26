import type { Visitor } from "./types";

export const LIST_PRICE = 17900;
export const COST = 9500;

// The price the storefront shows, in cents.
export function quote(who: Visitor): number {
  return LIST_PRICE;
}
