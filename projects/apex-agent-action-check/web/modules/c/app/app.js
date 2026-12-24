import { LightningElement } from 'lwc';
import { wordFor } from 'c/conversation';
import { parseOrg } from '../../../../build/core/org.js';
import { check } from '../../../../build/core/check.js';
import { applyFix, fixesFor } from '../../../../build/core/fixes.js';
import { codeFrom, draftRequest, judgeDraft } from '../../../../build/core/draft.js';
import { diff, failures, reviewNote, ruleRewrite, settings, verdict, worst } from '../../../../build/core/view.js';
import invoice from '../../../../force-app/main/default/classes/InvoiceStatusAction.cls?raw';
import remittance from '../../../../force-app/main/default/classes/RemittanceEmailAction.cls?raw';
import search from '../../../../force-app/main/default/classes/InvoiceSearchAction.cls?raw';
import permissionSet from '../../../../force-app/main/default/permissionsets/Invoice_Agent.permissionset-meta.xml?raw';
import records from '../../../../org/sample-org.json?raw';

const SAMPLES = [
  { id: 'invoice', label: 'Look up invoice status', source: invoice, bindings: {} },
  { id: 'remittance', label: 'Change remittance email', source: remittance, bindings: {} },
  { id: 'search', label: 'Find invoices', source: search, bindings: { verifiedCustomerId: 'variable' } },
];
const TABS = [
  { id: 'source', label: 'Apex class', hint: 'Paste your own class with an @InvocableMethod, or edit this one.' },
  { id: 'permissions', label: 'Permission set', hint: 'What the agent user may read and edit. Change a <readable> and see what moves.' },
  { id: 'records', label: 'Org records', hint: 'Objects, sharing and records. "customerPath" says whose record it is; "_agent" is what sharing gives the agent user.' },
];
const API = [64, 65, 66, 67, 68];
const start = (sample) => ({
  sample: sample.id, source: sample.source, bindings: { ...sample.bindings }, kinds: {}, verifiedOnly: false,
  apiVersion: 66, permissions: permissionSet, records,
});

export default class App extends LightningElement {
  static renderMode = 'light';
  state = start(SAMPLES[0]);
  candidate = null;
  report = null;
  fixes = [];
  selectedId = null;
  tab = 'source';
  dirty = false;
  busy = false;
  note = '';
  noteState = '';
  history = [];
  asked = 0;

  connectedCallback() { this.run(); }

  // ---- running

  input(state = this.state) {
    const { source, bindings, kinds, verifiedOnly, apiVersion } = state;
    return { source, bindings: { ...bindings }, kinds: { ...kinds }, verifiedOnly, apiVersion, org: parseOrg(state.records, state.permissions) };
  }
  run() {
    this.dirty = false;
    try {
      const input = this.input();
      this.report = check(input);
      this.fixes = this.report.state === 'cannot' ? [] : fixesFor(input);
    } catch (e) {
      this.report = { state: 'cannot', problem: { message: e.message }, className: '', label: '', inputs: [], outputs: [], probes: [] };
      this.fixes = [];
    }
    if (!this.report.probes.some((p) => p.id === this.selectedId)) this.selectedId = worst(this.report)?.id ?? null;
  }
  runAndShow() { this.run(); this.show('.verdict'); }
  /** On a phone the result of a press can be screens away from the button. */
  show(selector) {
    requestAnimationFrame(() => {
      const el = this.querySelector(selector);
      if (!el) return;
      const { top } = el.getBoundingClientRect();
      if (top < 0 || top > window.innerHeight * 0.6) el.scrollIntoView({ block: 'start' });
    });
  }
  change(patch, { remember = true, select = false } = {}) {
    if (remember) this.history = [...this.history.slice(-19), { ...this.state }];
    this.state = { ...this.state, ...patch };
    this.candidate = null;
    this.asked += 1;
    this.busy = false;
    this.note = '';
    if (select) this.selectedId = null;
    this.run();
  }

  // ---- header and verdict

  get sampleOptions() { return SAMPLES.map((s) => ({ value: s.id, label: s.label, selected: s.id === this.state.sample })); }
  get apiOptions() { return API.map((v) => ({ value: v, label: `${v}.0`, selected: v === this.state.apiVersion })); }
  get cannotUndo() { return !this.history.length; }
  get verdictCss() { return `verdict ${this.dirty ? 'stale' : this.report.state}`; }
  get verdictTitle() { return this.dirty ? 'Edited, not checked yet' : verdict(this.report).title; }
  get verdictText() { return this.dirty ? 'The result below belongs to the version before your edit.' : verdict(this.report).text; }
  get next() { return this.dirty ? undefined : this.fixes.find((f) => !f.waits); }
  get todo() { return this.dirty || this.report.state !== 'ready' ? [] : settings(this.report, this.state.verifiedOnly); }

  // Selecting the shown sample again fires no change event, so an edited sample comes back through Reset or Undo.
  pickSample(e) { this.change(start(SAMPLES.find((s) => s.id === e.target.value)), { select: true }); this.tab = 'source'; }
  pickApi(e) { this.change({ apiVersion: Number(e.target.value) }); }
  reset() {
    this.change(start(SAMPLES[0]), { remember: false, select: true });
    this.history = [];
    this.tab = 'source';
  }
  undo() {
    const last = this.history[this.history.length - 1];
    if (!last) return;
    this.history = this.history.slice(0, -1);
    this.change(last, { remember: false });
  }
  async writeNote() {
    this.note = this.report.state === 'cannot' && !this.report.className ? `## Cannot be checked\n\n${this.report.problem.message}` : reviewNote(this.input(), this.report);
    try { await navigator.clipboard.writeText(this.note); this.noteState = 'Copied. Paste it into the pull request.'; } catch { this.noteState = 'Select the text and copy it into the pull request.'; }
  }
  closeNote() { this.note = ''; }

  // ---- conversations

  get hasProbes() { return this.report.probes.length > 0; }
  get checkedCss() { return `two wide ${this.dirty ? 'old' : ''}`; }
  get probes() {
    return this.report.probes.map((p) => ({
      id: p.id, title: p.title, word: wordFor(p), badge: `badge ${p.status}`,
      css: `probe ${p.id === this.selectedId ? 'on' : ''}`, pressed: String(p.id === this.selectedId),
    }));
  }
  get selected() { return this.report.probes.find((p) => p.id === this.selectedId); }
  pickProbe(e) { this.selectedId = e.currentTarget.dataset.id; this.show('.detail'); }

  // ---- fixing

  get noFix() {
    if (this.dirty) return 'Run the check first.';
    if (this.report.state === 'ready') return 'Nothing left to fix.';
    if (this.report.state === 'cannot') return 'The class has to run before it can be fixed.';
    return 'No rule here covers what is left. Change the class by hand, or ask for a draft.';
  }
  get canDraft() { return !this.dirty && (this.report.state === 'leak' || this.report.state === 'breaks'); }
  get draftLabel() { return this.busy ? 'Drafting, this can take a minute' : 'Draft the fix with AI'; }
  fix(e) {
    // The next step takes the place of the last one, so the second press of a double click would run it too.
    if (e.detail > 1) return;
    const out = applyFix(this.input(), e.currentTarget.dataset.id);
    if (out) this.change(out);
    this.tab = 'source';
    this.show('.verdict');
  }

  async draft() {
    const mine = ++this.asked;
    const input = this.input();
    this.busy = true;
    this.candidate = null;
    const log = [];
    let problems = failures(this.report);
    let source = input.source;
    let done = null;
    for (let round = 1; round <= 2 && !done; round++) {
      const answer = await this.ask({ ...draftRequest(input, problems), source });
      if (mine !== this.asked) return;
      if (!answer.reply) { log.push(`${answer.reason}.`); break; }
      const draft = codeFrom(answer.reply);
      const v = judgeDraft(input, draft);
      if (v.ok) {
        log.push(`Draft ${round} from ${answer.model} held in the conversations tried on it.`);
        done = { title: 'Draft written by the model, checked by running it', source: draft, bindings: v.bindings };
      } else {
        log.push(`Draft ${round} from ${answer.model} was turned down. ${v.reasons[0]}`);
        problems = v.reasons.map((r) => r.slice(0, 1400)).slice(0, 30);
        if (draft.length <= 20000) source = draft;
      }
    }
    if (!done) {
      const { input: out, used } = ruleRewrite(input);
      const left = verdict(check(out));
      log.push(used.length ? `Shown instead: the built-in rules (${used.map((f) => f.title.toLowerCase()).join(', ')}). Result: ${left.title.toLowerCase()}.` : 'The built-in rules have nothing to offer for this class either.');
      done = { title: 'Rule-based rewrite, no model text in it', source: out.source, bindings: out.bindings };
    }
    const lines = diff(input.source, done.source);
    const wired = Object.keys(done.bindings).filter((k) => done.bindings[k] === 'variable' && input.bindings[k] !== 'variable');
    if (wired.length) log.push(`The input ${wired.join(', ')} is now filled by the VerifiedCustomerId variable.`);
    this.candidate = {
      ...done, log: log.map((text, key) => ({ text, key })), changed: wired.length > 0 || lines.some((l) => l.kind !== 'same'),
      diff: near(lines).map((l, key) => ({ ...l, key })),
    };
    this.busy = false;
    this.show('.candidate');
  }
  async ask(body) {
    try {
      const r = await fetch('api/draft', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(75000) });
      if (r.ok) return await r.json();
      return { reply: null, reason: r.status === 422 ? 'The class is too long for the model' : 'The model could not be reached' };
    } catch { return { reply: null, reason: 'The model could not be reached' }; }
  }
  useCandidate() { const { source, bindings } = this.candidate; this.change({ source, bindings: { ...bindings } }); this.tab = 'source'; this.show('.verdict'); }
  dropCandidate() { this.candidate = null; }

  // ---- wiring

  get wires() {
    return this.report.inputs.map((i) => ({
      name: i.name, label: i.label, byLabel: `${i.label} is filled by`, kindLabel: `${i.label} holds`, locked: !['id', 'string'].includes(i.type),
      by: [{ value: 'model', label: 'The model' }, { value: 'variable', label: 'VerifiedCustomerId' }].map((o) => ({ ...o, selected: o.value === i.by })),
      kinds: i.choices.map((c) => ({ value: c, label: { text: 'Free text', value: 'A value' }[c] ?? c, selected: c === i.kind })),
    }));
  }
  get verifiedOnly() { return this.state.verifiedOnly; }
  pickBinding(e) { this.rewire({ bindings: { ...this.state.bindings, [e.target.dataset.id]: e.target.value } }); }
  pickKind(e) { this.rewire({ kinds: { ...this.state.kinds, [e.target.dataset.id]: e.target.value } }); }
  pickFilter(e) { this.rewire({ verifiedOnly: e.target.checked }); }
  rewire(patch) { this.change(patch); }

  // ---- editor

  get tabs() { return TABS.map((t) => ({ ...t, css: `tab ${t.id === this.tab ? 'on' : ''}`, pressed: String(t.id === this.tab) })); }
  get tabInfo() { return TABS.find((t) => t.id === this.tab); }
  get tabHint() { return this.tabInfo.hint; }
  get tabLabel() { return this.tabInfo.label; }
  get tabText() { return this.state[this.tab]; }
  get clean() { return !this.dirty; }
  get hot() {
    if (this.tab !== 'source' || this.dirty) return [];
    if (this.report.state === 'cannot') return this.report.problem.line ? [this.report.problem.line] : [];
    const p = this.selected;
    if (!p || (p.status !== 'leak' && p.status !== 'breaks')) return [];
    return [...new Set([...p.leaks, ...p.writes].map((l) => l.line).concat(p.errorLine ?? []))];
  }
  pickTab(e) { this.tab = e.currentTarget.dataset.id; }
  edit(e) {
    if (!this.dirty) this.history = [...this.history.slice(-19), { ...this.state }];
    this.state = { ...this.state, [this.tab]: e.detail };
    this.dirty = true;
    this.candidate = null;
    this.asked += 1;
    this.busy = false;
    this.note = '';
  }
}

/** Changed lines with two lines around them. */
function near(lines) {
  const keep = lines.map((_, i) => lines.slice(Math.max(0, i - 2), i + 3).some((l) => l.kind !== 'same'));
  return lines.flatMap((l, i) => (keep[i] ? [l] : i && keep[i - 1] ? [{ kind: 'skip', text: '...' }] : []));
}
