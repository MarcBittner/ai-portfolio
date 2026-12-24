import { LightningElement } from 'lwc';

export default class App extends LightningElement {
  org;
  error;
  view = 'release';

  async connectedCallback() {
    try {
      const response = await fetch('/api/org');
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      this.org = await response.json();
    } catch (error) {
      this.error = `The sample org did not load (${error.message}). Reload the page.`;
    }
  }

  get isRelease() {
    return this.view === 'release';
  }
  get isAccess() {
    return this.view === 'access';
  }
  get releasePressed() {
    return String(this.isRelease);
  }
  get accessPressed() {
    return String(this.isAccess);
  }

  showRelease() {
    this.view = 'release';
  }
  showAccess() {
    this.view = 'access';
  }
}
