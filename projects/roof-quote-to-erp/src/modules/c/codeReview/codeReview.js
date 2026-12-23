import { LightningElement } from 'lwc';

export default class CodeReview extends LightningElement {
  static renderMode = 'light';
  source = '';
  result;
  error = '';
  samples = { delivered: '', reworked: '' };

  async connectedCallback() {
    this.samples = await (await fetch('/api/samples')).json();
    if (!this.source) this.source = this.samples.delivered;
  }

  renderedCallback() {
    const area = this.querySelector('textarea');
    if (area && area.value !== this.source) area.value = this.source;
  }

  loadDelivered() { this.load(this.samples.delivered); }
  loadReworked() { this.load(this.samples.reworked); }
  load(text) {
    this.source = text;
    this.result = undefined;
    this.error = '';
  }
  edit(event) {
    this.source = event.target.value;
    this.result = undefined;
  }

  async run() {
    this.error = '';
    this.result = undefined;
    try {
      const response = await fetch('/api/review', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source: this.source }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
      this.result = data;
    } catch (error) {
      this.error = error.message;
    }
  }

  get verdictTone() { return this.result.blockers ? 'bad' : this.result.findings.length ? 'warn' : 'good'; }
  get summary() {
    const n = this.result.findings.length;
    return n ? `${n} finding(s), ${this.result.blockers} of them blocking.` : 'No rule in this list fired.';
  }
}
