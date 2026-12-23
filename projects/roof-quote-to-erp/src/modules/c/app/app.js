import { LightningElement } from 'lwc';

export default class App extends LightningElement {
  static renderMode = 'light';
  tab = 'quote';
  quote;

  showQuote() { this.tab = 'quote'; }
  showErp() { this.tab = 'erp'; }
  showReview() { this.tab = 'review'; }
  takeQuote(event) {
    this.quote = event.detail;
    this.tab = 'erp';
  }

  get quoteClass() { return this.tab === 'quote' ? 'tab on' : 'tab'; }
  get erpClass() { return this.tab === 'erp' ? 'tab on' : 'tab'; }
  get reviewClass() { return this.tab === 'review' ? 'tab on' : 'tab'; }
  get quoteHidden() { return this.tab === 'quote' ? '' : 'hidden'; }
  get erpHidden() { return this.tab === 'erp' ? '' : 'hidden'; }
  get reviewHidden() { return this.tab === 'review' ? '' : 'hidden'; }
}
