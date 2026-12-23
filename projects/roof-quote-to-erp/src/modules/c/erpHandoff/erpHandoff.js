import { LightningElement, api } from 'lwc';
import { newLedger, submit, mapAndResend, reconcile, SCENARIOS, OWNERSHIP } from '../../../lib/erp.js';

const usd = (n) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' });
const TONES = { Booked: 'good', 'Needs a person': 'bad', Sending: 'warn' };

export default class ErpHandoff extends LightningElement {
  static renderMode = 'light';
  @api quote;
  ledger = newLedger();
  scenario = 'ok';
  matchOnKey = true;
  report;
  version = 0;
  scenarios = Object.entries(SCENARIOS).map(([value, label]) => ({ value, label }));
  ownership = OWNERSHIP;

  pick(event) { this.scenario = event.target.value; }
  toggle(event) { this.matchOnKey = event.target.checked; }
  send() {
    submit(this.ledger, this.quote, { scenario: this.scenario, matchOnKey: this.matchOnKey });
    this.changed();
  }
  resend(event) {
    mapAndResend(this.ledger, event.target.dataset.key);
    this.changed();
  }
  clear() {
    this.ledger = newLedger();
    this.changed();
  }
  check() { this.report = reconcile(this.ledger); }
  changed() {
    this.report = undefined;
    this.version += 1;
  }

  get quoteText() { return `${this.quote.account.label}, ${this.quote.squares} squares, ${usd(this.quote.net)}, books in ${this.quote.account.erp}.`; }
  get hasOrders() { return this.version > 0 && this.ledger.orders.length > 0; }
  get orders() {
    return this.version < 0 ? [] : this.ledger.orders.map((o) => ({ ...o, totalText: usd(o.total), tone: TONES[o.status], stuck: o.status === 'Needs a person' }));
  }
  get log() { return this.version < 0 ? [] : [...this.ledger.log]; }
  get reportTone() { return this.report.issues.length ? 'bad' : 'good'; }
  get reportSummary() {
    const n = this.report.issues.length;
    return n ? `${n} problem(s) across ${this.report.checked} order(s).` : `${this.report.checked} order(s) checked. Salesforce and ERP agree.`;
  }
}
