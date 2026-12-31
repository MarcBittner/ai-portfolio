// The customer's app as it is stored: TypeScript source text. The build step bundles it.
const head = `
export type Order = { id: string; customer: string; bread: string; pickup_time?: string | null };
export type Form = { customer?: string; bread?: string; pickupTime?: string };
const esc = (s: unknown) => String(s ?? '').replace(/[&<>"]/g, (c) => '&#' + c.charCodeAt(0) + ';');
const breads = ['Sourdough', 'Rye', 'Baguette'];
const shell = (version: number, tint: string, body: string) => \`<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Corner Bakery</title>
<style>body{font:14px system-ui,sans-serif;margin:0;background:\${tint};color:#1c1917}main{padding:10px 14px}
h1{font-size:17px;margin:0 0 6px;display:flex;justify-content:space-between;gap:8px}
h1 span{font-size:12px;background:#1c1917;color:#fff;border-radius:99px;padding:2px 9px}
label{display:block;margin:5px 0}input,select{font:inherit;padding:3px 6px;width:100%;box-sizing:border-box;border:1px solid #a8a29e;border-radius:6px}
button{font:inherit;margin-top:6px;padding:5px 12px;border:0;border-radius:6px;background:#1c1917;color:#fff}
li{margin:2px 0}ul{padding-left:18px;margin:8px 0}</style><main><h1>Corner Bakery <span>version \${version}</span></h1>\${body}</main>\`;
const select = () => '<label>Bread<select name="bread">' + breads.map((b) => '<option>' + b + '</option>').join('') + '</select></label>';
`;

export const V1 = `${head}
export const version = 1;
export const columns = ['customer', 'bread'] as const;
export function toRow(form: Form) {
  return { customer: String(form.customer || 'Guest').slice(0, 40), bread: breads.includes(form.bread ?? '') ? form.bread! : breads[0] };
}
export function page(orders: Order[]) {
  return shell(1, '#fefce8', '<form method="post" action="order"><label>Your name<input name="customer" value="Ada"></label>' + select() +
    '<button>Order</button></form><ul>' + orders.map((o) => '<li>' + esc(o.customer) + ': ' + esc(o.bread) + '</li>').join('') + '</ul>');
}
`;

const v2 = (pickup: string) => `${head}
export const version = 2;
export const columns = ['customer', 'bread', 'pickup_time'] as const;
export function toRow(form: Form) {
  const times: { pickup?: { time?: string } } = form as never;
  return {
    customer: String(form.customer || 'Guest').slice(0, 40),
    bread: breads.includes(form.bread ?? '') ? form.bread! : breads[0],
    pickup_time: String(${pickup}).slice(0, 5),
  };
}
export function page(orders: Order[]) {
  return shell(2, '#ecfdf5', '<form method="post" action="order"><label>Your name<input name="customer" value="Ada"></label>' + select() +
    '<label><b>New: pick-up time</b><input type="time" name="pickupTime" value="08:30"></label><button>Order</button></form><ul>' +
    orders.map((o) => '<li>' + esc(o.customer) + ': ' + esc(o.bread) + (o.pickup_time ? ', pick up ' + esc(o.pickup_time) : '') + '</li>').join('') + '</ul>');
}
`;

export const V2 = v2("form.pickupTime || '08:30'");
// The fault: it reads a field the form never sends, so every real order throws.
export const V2_BROKEN = v2('times.pickup!.time');
