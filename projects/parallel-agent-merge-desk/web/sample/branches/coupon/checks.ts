import { startOrder, total } from "./checkout";

check("Coupon START40 takes $40 off the first order", () => {
  const who = { browserId: "b1" };
  const without = total(who, startOrder(who));
  const withIt = total(who, startOrder(who, { coupon: "START40" }));
  same(without - withIt, 4000, "cents taken off");
});
