import { LightningElement } from 'lwc';
import { configure, ACCOUNTS, MEMBRANES, ATTACHMENTS, INSULATION, WARRANTIES } from '../../../lib/pricing.js';

const options = (map) => Object.entries(map).map(([value, v]) => ({ value, label: v.label ?? v }));
const usd = (n) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' });

export default class QuoteBuilder extends LightningElement {
  static renderMode = 'light';
  input = { account: 'dist', area: 24000, membrane: 'tpo60', attachment: 'adhered', insulation: 'iso2', warranty: 20, repDiscount: 5 };
  approved = false;
  accounts = options(ACCOUNTS);
  membranes = options(MEMBRANES);
  attachments = options(ATTACHMENTS);
  insulations = options(INSULATION);
  warranties = WARRANTIES.map((y) => ({ value: String(y), label: `${y} years` }));
  ready = false;

  renderedCallback() {
    if (this.ready) return;
    this.ready = true;
    for (const select of this.querySelectorAll('select')) select.value = String(this.input[select.name]);
  }

  change(event) {
    this.input = { ...this.input, [event.target.name]: event.target.value };
    this.approved = false;
  }
  approve(event) { this.approved = event.target.checked; }
  sendQuote() {
    this.dispatchEvent(new CustomEvent('sendquote', { detail: { ...this.result, id: Date.now() } }));
  }

  get result() { return configure(this.input); }
  get blocked() { return this.result.errors.length > 0; }
  get lines() {
    return this.result.lines.map((l) => ({ ...l, qtyText: `${l.qty} ${l.unit}${l.unit === 'box' ? 'es' : 's'}`, priceText: usd(l.price), totalText: usd(l.total) }));
  }
  get waterfall() {
    return this.result.waterfall.map((w, i) => ({ ...w, amountText: i ? usd(w.amount) : '', runningText: usd(w.running) }));
  }
  get netText() { return usd(this.result.net); }
  get needsApproval() { return this.result.approvals.length > 0; }
  get cannotSend() { return this.needsApproval && !this.approved; }
}
