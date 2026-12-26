import { groupFor } from "./groups";
import type { Visitor } from "./types";

export const LIST_PRICE = 17900;
export const COST = 9500;

// The price the storefront shows, in cents.
export function quote(who: Visitor): number {
  return groupFor("checkout-price", { browserId: who.browserId }) === "B" ? 14900 : LIST_PRICE;
}
