import type { Cart, Code, Line, Settings } from "./types";

export const SETTINGS: Settings = {
  minQuantity: 3,
  percentage: 25,
  includeSubscriptions: true,
  combinesWith: { productDiscounts: true, orderDiscounts: true },
  floor: 0,
  perOrderCost: 5,
  perBagCost: 5,
};

const CHEWS_ID = "gid://shopify/ProductVariant/303";
export const CODES: Code[] = [
  { code: "WELCOME20", title: "20% off the first order", class: "ORDER", percentage: 20, combinesWith: { productDiscounts: true, orderDiscounts: false } },
  { code: "CHEWS5", title: "$5 off each pack of dental chews", class: "PRODUCT", fixedPerItem: 5, onlyVariant: CHEWS_ID, combinesWith: { productDiscounts: true, orderDiscounts: true } },
];

export const DRAFT = `// Launch offer: buy 3 bags of food, get a percentage off those bags.
export function cartLinesDiscountsGenerateRun(input) {
  const { minQuantity, percentage } = JSON.parse(input.discount.metafield.value);

  const bags = input.cart.lines.filter((line) => line.merchandise.product.hasAnyTag);
  const targets = bags.filter((line) => line.quantity >= minQuantity);

  if (targets.length === 0) return { operations: [] };

  return {
    operations: [
      {
        productDiscountsAdd: {
          selectionStrategy: "ALL",
          candidates: [
            {
              message: \`\${percentage}% off \${minQuantity} bags or more\`,
              targets: targets.map((line) => ({ cartLine: { id: line.id } })),
              value: { percentage: { value: percentage } },
            },
          ],
        },
      },
    ],
  };
}
`;

type Item = keyof typeof GOODS;
const GOODS = {
  chicken: { id: "gid://shopify/ProductVariant/301", title: "Adult chicken kibble, 12 lb", price: 6400, cost: "22.00", food: true },
  salmon: { id: "gid://shopify/ProductVariant/302", title: "Puppy salmon kibble, 8 lb", price: 5200, cost: "18.00", food: true },
  chews: { id: CHEWS_ID, title: "Dental chews", price: 2400, cost: "7.00", food: false },
  topper: { id: "gid://shopify/ProductVariant/304", title: "Bone broth topper", price: 1200, cost: "4.50", food: false },
  donation: { id: "", title: "Shelter donation", price: 500, cost: "5.00", food: false },
};
const money = (cents: number) => (cents / 100).toFixed(2);

/** 600 invented carts, one week. The groups are written out so the counts on the page can be checked by hand. */
export function sampleCarts(): Cart[] {
  const carts: Cart[] = [];
  const add = (times: number, items: [Item, number][], { sub = false, code = null }: { sub?: boolean; code?: string | null } = {}) => {
    for (let i = 0; i < times; i++) {
      const lines = items.map(([item, quantity], n): Line => {
        const g = GOODS[item];
        const onPlan = sub && g.food;
        const each = onPlan ? Math.round(g.price * 0.7) : g.price;
        return {
          id: `gid://shopify/CartLine/${n + 1}`,
          quantity,
          cost: { amountPerQuantity: { amount: money(each) }, compareAtAmountPerQuantity: onPlan ? { amount: money(g.price) } : null, subtotalAmount: { amount: money(each * quantity) } },
          sellingPlanAllocation: onPlan ? { sellingPlan: { id: "gid://shopify/SellingPlan/1", name: "Every 4 weeks, 30% off the first order" } } : null,
          merchandise: item === "donation" ? { __typename: "CustomProduct", title: g.title } : { __typename: "ProductVariant", id: g.id, title: g.title, product: { id: g.id.replace("Variant", ""), hasAnyTag: g.food } },
          unitCost: g.cost,
        };
      });
      carts.push({ id: `cart-${String(carts.length + 1).padStart(3, "0")}`, code, lines });
    }
  };
  // Subscription, launch offer and welcome code on one cart: the stack that sells below cost.
  add(36, [["chicken", 3]], { sub: true, code: "WELCOME20" });
  add(22, [["salmon", 3]], { sub: true, code: "WELCOME20" });
  // Three bags with less on top. All of these still earn money.
  add(40, [["chicken", 3]], { sub: true });
  add(60, [["chicken", 3]]);
  add(45, [["chicken", 3]], { code: "WELCOME20" });
  // Three bags and a donation, which is not a product.
  add(27, [["chicken", 3], ["donation", 1]]);
  // Three bags of two kinds.
  add(30, [["chicken", 2], ["salmon", 1]]);
  // One or two bags: the offer is not for them.
  add(90, [["chicken", 1]]);
  add(50, [["salmon", 2]]);
  add(40, [["chicken", 1]], { sub: true });
  add(35, [["salmon", 1], ["topper", 2]]);
  add(25, [["chicken", 2]], { code: "WELCOME20" });
  // No food at all.
  add(55, [["chews", 1]]);
  add(30, [["chews", 2]], { code: "CHEWS5" });
  add(15, [["topper", 3]]);
  return carts;
}
