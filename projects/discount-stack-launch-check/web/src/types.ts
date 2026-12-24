// A cart line has the shape a Shopify discount function receives. unitCost and code are the store's own additions
// and are taken out before the function sees the cart.
export interface Line {
  id: string;
  quantity: number;
  cost: { amountPerQuantity: { amount: string }; compareAtAmountPerQuantity: { amount: string } | null; subtotalAmount: { amount: string } };
  sellingPlanAllocation: { sellingPlan: { id: string; name: string } } | null;
  merchandise:
    | { __typename: "ProductVariant"; id: string; title: string; product: { id: string; hasAnyTag: boolean } }
    | { __typename: "CustomProduct"; title: string };
  unitCost: string;
}
export interface Cart { id: string; code: string | null; lines: Line[] }

export type DiscountClass = "PRODUCT" | "ORDER";
export interface Combines { productDiscounts: boolean; orderDiscounts: boolean }
/** A code that is already live. */
export interface Code { code: string; title: string; class: DiscountClass; percentage?: number; fixedPerItem?: number; onlyVariant?: string; combinesWith: Combines }

export interface Settings {
  minQuantity: number;
  percentage: number;
  /** Whether the advert promises the offer to subscribers, and what the function is told in its metafield. */
  includeSubscriptions: boolean;
  combinesWith: Combines;
  floor: number;
  perOrderCost: number;
  perBagCost: number;
}

export interface Target { cartLine: { id: string; quantity?: number | null } }
export interface Value { percentage?: { value: number }; fixedAmount?: { amount: number; appliesToEachItem?: boolean } }
export interface ProductCandidate { message?: string; targets: Target[]; value: Value }
export interface OrderCandidate { message?: string; targets: { orderSubtotal: { excludedCartLineIds: string[] } }[]; value: Value }
export type Operation =
  | { productDiscountsAdd: { candidates: ProductCandidate[]; selectionStrategy: "ALL" | "FIRST" | "MAXIMUM" } }
  | { orderDiscountsAdd: { candidates: OrderCandidate[]; selectionStrategy: "FIRST" | "MAXIMUM" } };

/** What the function did with one cart: its operations, or the reason the platform would drop them. */
export type Answer = { ok: true; operations: Operation[] } | { ok: false; error: string };
