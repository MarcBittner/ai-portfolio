import { ORDERS } from "./data";
import { Cond, Effect, Order, Rule, Trigger } from "./types";

const DUTY_RATE = 0.08;

const holds = (o: Order, c: Cond): boolean => {
  const v = c.field === "channel" ? o.channel : c.field === "country" ? o.country : c.field === "total" ? o.total : o.overdueDays;
  return c.op === "=" ? v === c.value : c.op === ">" ? Number(v) > Number(c.value) : Number(v) < Number(c.value);
};

export function fires(o: Order): Trigger[] {
  const t: Trigger[] = ["order.placed"];
  if (o.shipped) t.push("order.shipped");
  if (o.overdueDays > 0) t.push("invoice.overdue");
  return t;
}

export function effectsFor(o: Order, rules: Rule[]): Effect[] {
  const out: Effect[] = [];
  const events = fires(o);
  rules.forEach((r, i) => {
    if (!events.includes(r.trigger) || !r.conds.every((c) => holds(o, c))) return;
    const detail: Record<Rule["action"], string> = {
      hold_for_approval: `held for ${r.arg} approval`,
      post_invoice: `invoice posted to ${r.arg === "qbo" ? "QuickBooks Online" : "Xero"}`,
      add_line: r.arg === "duties" ? `duties line +$${(o.total * DUTY_RATE).toFixed(2)} (${DUTY_RATE * 100}% flat rate)` : `${r.arg} line added`,
      notify: `${r.arg} notified`,
      create_shipment: `shipment created with ${r.arg.toUpperCase()}`,
    };
    out.push({ rule: i, action: r.action, detail: detail[r.action] });
  });
  return out;
}

export class Tenant {
  rules: Rule[] = [];
  decisions = new Map<string, boolean>();
  touched = Date.now();
  orders = ORDERS;

  status(o: Order): string {
    const held = effectsFor(o, this.rules).some((e) => e.action === "hold_for_approval");
    const d = this.decisions.get(o.id);
    if (held && d === undefined) return "on hold";
    if (held && d === false) return "rejected";
    return o.shipped ? "shipped" : "open";
  }
}
