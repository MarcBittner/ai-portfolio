import { LightningElement, api } from 'lwc';

export default class ReleaseCheck extends LightningElement {
  @api org;
  selected;
  edits = {};
  result;
  error;
  busy = false;
  sequence = 0;

  connectedCallback() {
    this.select(this.org.changes[0].id);
  }

  renderedCallback() {
    // LWC sets `value` on a textarea as an attribute only, which the browser does not display
    for (const area of this.template.querySelectorAll('textarea')) {
      const file = this.files.find((f) => f.path === area.dataset.path);
      if (file && area.value !== file.text) area.value = file.text;
    }
  }

  select(id) {
    this.selected = id;
    this.edits = {};
    this.run();
  }

  get change() {
    return this.org.changes.find((c) => c.id === this.selected);
  }
  get items() {
    return this.org.changes.map((c) => ({
      id: c.id,
      label: `${c.id} ${c.title}`,
      pressed: String(c.id === this.selected)
    }));
  }
  get files() {
    return this.change.files.map((f) => ({
      path: f.path,
      current: f.current,
      text: this.edits[f.path] ?? f.text,
      label: `Proposed ${f.path}`
    }));
  }
  get hasFix() {
    return Boolean(this.change.fixed);
  }
  get verdictClass() {
    return `verdict ${this.result.verdict === 'READY' ? 'pass' : this.result.verdict === 'BLOCKED' ? 'block' : 'review'}`;
  }
  get checks() {
    return this.result.checks.map((c, i) => ({
      ...c,
      key: i,
      mark: c.status.toUpperCase(),
      cls: `mark ${c.status}`,
      detail: c.found.join('; ')
    }));
  }
  get access() {
    const rows = (pairs, change) =>
      pairs.map((p) => ({
        key: `${change}-${p.userId}-${p.caseId}`,
        change,
        who: p.external ? `${p.user} (portal)` : p.user,
        record: `${p.caseId} ${p.subject}`,
        pii: p.pii ? 'Yes' : 'No',
        why: p.reasons.join('; ')
      }));
    return [...rows(this.result.gained, 'Gains'), ...rows(this.result.lost, 'Loses')];
  }
  get hasAccess() {
    return this.access.length > 0;
  }

  pick(event) {
    this.select(event.currentTarget.dataset.id);
  }
  edit(event) {
    this.edits = { ...this.edits, [event.target.dataset.path]: event.target.value };
  }
  useFix() {
    this.edits = { ...this.change.fixed };
    this.run();
  }
  reset() {
    this.select(this.selected);
  }

  async run() {
    const sequence = ++this.sequence;
    this.busy = true;
    this.error = undefined;
    try {
      const response = await fetch('/api/check', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ changeId: this.selected, files: this.edits })
      });
      const body = await response.json();
      if (sequence !== this.sequence) return;
      this.result = response.ok ? body : undefined;
      this.error = response.ok ? undefined : body.error;
    } catch (error) {
      if (sequence !== this.sequence) return;
      this.result = undefined;
      this.error = `The check did not run (${error.message}).`;
    }
    this.busy = false;
  }

  download() {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([this.result.evidence], { type: 'text/markdown' }));
    link.download = `${this.selected}-release-evidence.md`;
    link.click();
    URL.revokeObjectURL(link.href);
  }
}
