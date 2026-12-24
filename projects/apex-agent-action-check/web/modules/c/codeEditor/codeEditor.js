import { LightningElement, api } from 'lwc';

export default class CodeEditor extends LightningElement {
  static renderMode = 'light';
  @api label;
  @api fieldId;
  @api hot = [];
  _value = '';
  shown;

  @api get value() { return this._value; }
  set value(v) { this._value = v; }

  get rows() {
    return this._value.split('\n').map((_, i) => ({ n: i + 1, css: this.hot.includes(i + 1) ? 'hot' : '' }));
  }
  get area() { return this.querySelector('textarea'); }

  // Written only when it differs, so that typing keeps the cursor where it is.
  renderedCallback() {
    if (this.area.value !== this._value) this.area.value = this._value;
    const first = Math.min(...this.hot);
    const key = `${this.fieldId}:${this.hot.join()}`;
    if (this.hot.length && this.shown !== key) {
      this.area.scrollTop = Math.max(0, (first - 6) * parseFloat(getComputedStyle(this.area).lineHeight));
      this.scrolled();
    }
    this.shown = key;
  }
  typed(e) {
    this._value = e.target.value;
    this.dispatchEvent(new CustomEvent('edit', { detail: this._value }));
  }
  scrolled() { this.querySelector('.gutter').scrollTop = this.area.scrollTop; }
}
