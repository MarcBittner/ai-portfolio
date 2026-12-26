import { startOrder, total } from "./checkout";
import { COUPONS, CREDITS } from "./discounts";
import { intakeEvent } from "./events";
import { QUESTIONS } from "./intake";
import { COST, quote } from "./price";
import { dueToShip } from "./refill";
import { cancel } from "./subscription";

const usd = (cents: number) => "$" + (cents / 100).toFixed(0);
const people = Array.from({ length: 200 }, (_, i) => ({ browserId: "browser-" + i, accountId: "account-" + i }));

check("The price shown before sign-in is the price charged", () => {
  const wrong = people.map((p) => {
    const before = { browserId: p.browserId };
    const order = startOrder(before);
    return { shown: quote(before), charged: total(p, order) };
  }).filter((x) => x.shown !== x.charged);
  if (wrong.length) {
    const worst = wrong.sort((a, b) => (b.charged - b.shown) - (a.charged - a.shown))[0];
    fail(`${wrong.length} of 200 visitors pay another price than they saw. One saw ${usd(worst.shown)} and was charged ${usd(worst.charged)}.`);
  }
});

check("No order is sold below what the medication costs", () => {
  let low = { cents: Infinity, how: "" };
  for (const p of people) for (const coupon in COUPONS) for (const credit in CREDITS) {
    const cents = total(p, startOrder(p, { coupon, credit }));
    if (cents < low.cents) low = { cents, how: `coupon ${coupon} and credit ${credit}` };
  }
  if (low.cents < COST) fail(`With ${low.how} an order sells for ${usd(low.cents)}. The medication costs ${usd(COST)}.`);
});

check("No health answer leaves in an analytics event", () => {
  const answers = Object.fromEntries(QUESTIONS.map((q) => [q.id, "answer-to-" + q.id]));
  const sent = JSON.stringify(intakeEvent(1, answers));
  const leaked = QUESTIONS.filter((q) => q.about === "health" && sent.includes("answer-to-" + q.id)).map((q) => q.id);
  if (leaked.length) fail(`The answer to "${leaked.join('", "')}" is sent to the analytics tool.`);
});

check("A cancelled patient gets no shipment", () => {
  const gone = cancel({ patient: "Ines", status: "active", nextShipDay: 3 });
  same(dueToShip([gone], 30), [], "patients shipped to");
});
