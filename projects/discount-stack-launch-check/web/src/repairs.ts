export interface Repair { id: string; title: string; why: string; edits: [string, string][] }

export const REPAIRS: Repair[] = [
  {
    id: "custom-product",
    title: "Survive a line that is not a product",
    why: "A donation or gift wrap line is a CustomProduct. It has no product, so reading product.hasAnyTag throws, and the buyer gets no discount at all.",
    edits: [["line.merchandise.product.hasAnyTag", "line.merchandise.product?.hasAnyTag"]],
  },
  {
    id: "count-across",
    title: "Count bags across the whole cart",
    why: "The draft wants the full quantity on one line. Two bags of one food and one of another are three bags, but on two lines.",
    edits: [["const targets = bags.filter((line) => line.quantity >= minQuantity);", "const count = bags.reduce((sum, line) => sum + line.quantity, 0);\n  const targets = count >= minQuantity ? bags : [];"]],
  },
  {
    id: "subscriptions",
    title: "Obey the subscriber setting",
    why: "The draft never reads includeSubscriptions. Until it does, the box 'Advertised to subscribers too' changes the advert but not the discount.",
    edits: [
      ["const { minQuantity, percentage } =", "const { minQuantity, percentage, includeSubscriptions } ="],
      ["input.cart.lines.filter(", "input.cart.lines\n    .filter((line) => includeSubscriptions || !line.sellingPlanAllocation)\n    .filter("],
    ],
  },
];

export const isRepaired = (code: string, r: Repair) => r.edits.every(([, to]) => code.includes(to));

/** The code with the repair made, or null when the lines it changes are not there any more. */
export function repair(code: string, r: Repair): string | null {
  if (isRepaired(code, r) || !r.edits.every(([from]) => code.includes(from))) return null;
  return r.edits.reduce((c, [from, to]) => c.replace(from, () => to), code);
}
