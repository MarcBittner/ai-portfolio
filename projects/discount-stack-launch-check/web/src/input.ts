import type { Cart, Settings } from "./types";

/** The input object of a discount function, without the costs that only the store knows. */
export function functionInput(cart: Cart, s: Settings) {
  return {
    cart: { lines: cart.lines.map(({ unitCost: _cost, ...line }) => line) },
    discount: {
      discountClasses: ["PRODUCT", "ORDER"],
      metafield: { value: JSON.stringify({ minQuantity: s.minQuantity, percentage: s.percentage, includeSubscriptions: s.includeSubscriptions }) },
    },
  };
}
