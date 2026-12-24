import { Component, DestroyRef, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { DeskApi } from './desk-api';
import { Exports } from './exports';
import { Decide, Groups } from './groups';
import { Action, Lookup, Option, Outcome, Rules, View } from './types';

const SERIES = ['HP', 'LS', 'SI'];

type Step = Omit<Action, 'series'>;

@Component({ selector: 'app-root', imports: [Groups, Exports], templateUrl: './app.html' })
export class App {
  private readonly api = inject(DeskApi);
  private readonly outcomeBox = viewChild<ElementRef<HTMLElement>>('outcomeBox');

  readonly page = signal<'move' | 'own'>('move');
  readonly view = signal<View | undefined>(undefined);
  readonly series = signal('HP');
  readonly busy = signal(false);
  readonly outcome = signal<Outcome | undefined>(undefined);
  readonly notice = signal('');
  readonly breakCopy = signal(false);
  readonly rules = signal<Rules | undefined>(undefined);
  readonly recordId = signal('HP-000010');
  readonly record = signal<Lookup | undefined>(undefined);
  readonly recordProblem = signal('');
  readonly title = signal('');
  readonly date = signal('');
  readonly access = signal('');

  readonly s = computed(() => this.view()?.selected);
  readonly moved = computed(() => this.s()?.answering === 'NEW');
  readonly harmless = computed(() => !!this.s()?.groups.some((g) => g.options.some((o) => o.breaks === 0)));
  readonly accessChoices = computed(() => (this.record()?.answeredBy === 'NEW' ? this.s()?.newAccess : this.s()?.oldAccess) ?? []);

  readonly textChoices = [['ISO_8859_1', 'ISO-8859-1'], ['WINDOWS_1252', 'Windows-1252'], ['UTF_8', 'UTF-8']];
  readonly yearChoices = [['PIVOT_30', '00 to 30 are 20xx, the rest 19xx'], ['ALWAYS_19', 'Every year is 19xx'], ['SERIES_START', 'Count from the start of the series']];
  readonly fileChoices = [['TEXT', 'Text mode for text files'], ['BINARY', 'Byte for byte']];

  constructor() {
    void this.follow();
    addEventListener('hashchange', this.follow);
    inject(DestroyRef).onDestroy(() => removeEventListener('hashchange', this.follow));
  }

  /** The address names the page or the series, so Back and reload stay in the app. */
  readonly follow = (): Promise<void> => {
    const name = location.hash.slice(1);
    if (name === 'compare') {
      this.page.set('own');
      return this.view() ? Promise.resolve() : this.work(() => this.refresh());
    }
    this.page.set('move');
    const code = SERIES.includes(name) ? name : 'HP';
    return code === this.s()?.code ? Promise.resolve() : this.choose(code);
  };

  go(name: string) {
    if (location.hash === `#${name}`) void this.follow();
    else location.hash = name;
  }

  async choose(code: string) {
    this.series.set(code);
    this.outcome.set(undefined);
    this.record.set(undefined);
    this.recordProblem.set('');
    this.recordId.set(`${code}-000010`);
    await this.work(() => this.refresh());
    // When it did not load, the buttons must still act on the series that is on the screen.
    if (this.series() === code) this.series.set(this.s()?.code ?? code);
  }

  useRule(option: Option) {
    return this.act({ type: 'RULES', rules: option.rules, stopAfter: this.stopAfter() });
  }

  saveRules() {
    return this.act({ type: 'RULES', rules: this.rules(), stopAfter: this.stopAfter() });
  }

  helpful() {
    return this.act({ type: 'HELPFUL_RULES', stopAfter: this.stopAfter() });
  }

  copy() {
    return this.act({ type: 'COPY', stopAfter: this.stopAfter() });
  }

  decide(d: Decide) {
    return this.act({ type: 'DECIDE', ...d });
  }

  setRule(name: 'text' | 'year' | 'files', event: Event) {
    this.rules.update((r) => r && { ...r, [name]: (event.target as HTMLSelectElement).value });
  }

  setCode(code: string, event: Event) {
    const value = (event.target as HTMLSelectElement).value;
    this.rules.update((r) => {
      if (!r) return r;
      const { [code]: _, ...codes } = r.codes;
      return { ...r, codes: value ? { ...codes, [code]: value } : codes };
    });
  }

  find(id = this.recordId()) {
    this.recordId.set(id.trim().toUpperCase());
    if (!/^[A-Z]{2}-\d{6}$/.test(this.recordId())) {
      this.record.set(undefined);
      this.recordProblem.set(`A record number looks like ${this.series()}-000010.`);
      return Promise.resolve();
    }
    return this.work(() => this.load());
  }

  async findFromList(id: string) {
    await this.find(id);
    document.getElementById('record')?.focus();
  }

  save() {
    const r = this.record();
    if (!r) return;
    const change: Action['change'] = {};
    if (this.title() !== r.answer.title) change.title = this.title();
    if (this.date() !== r.answer.date) change.date = this.date();
    if (this.access() !== r.access) change.access = this.access();
    return this.act({ type: 'EDIT', id: r.answer.id, rev: r.rev, change });
  }

  act(step: Step) {
    if (this.busy()) return;
    return this.work(async () => {
      this.outcome.set(await this.api.act({ ...step, series: this.series() }));
      if (step.stopAfter) this.breakCopy.set(false);
      await this.refresh();
      if (this.record()) await this.load();
      this.showOutcome();
    });
  }

  reset() {
    if (this.busy()) return;
    return this.work(async () => {
      await this.api.reset();
      this.record.set(undefined);
      this.recordProblem.set('');
      this.breakCopy.set(false);
      this.series.set('HP');
      this.recordId.set('HP-000010');
      await this.refresh();
      this.page.set('move');
      this.go('HP');
      this.outcome.set({ done: true, headline: 'The sample data is as it was at the start.', steps: [] });
      this.showOutcome();
    });
  }

  report() {
    return this.work(async () => {
      const text = await this.api.text(`/api/series/${this.series()}/report`);
      const link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }));
      link.download = `sign-off-${this.series()}.txt`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
  }

  when(at: string): string {
    return at.replace('T', ' ').replace('Z', ' UTC');
  }

  accessName(code: string): string {
    return { OPEN: 'open', PART: 'partly closed', CLOSED: 'closed' }[code] ?? code;
  }

  private stopAfter(): number | undefined {
    if (!this.breakCopy()) return undefined;
    return this.series() === 'SI' ? 10 : this.series() === 'LS' ? 50 : 100;
  }

  private async refresh() {
    const view = await this.api.view(this.series());
    if (view.selected.code !== this.series()) return; // The visitor has gone on to another series.
    this.view.set(view);
    this.rules.set(view.selected.rules);
    if (this.api.repeated) this.notice.set(`The server had been stopped. The sample was loaded again and ${this.api.repeated === 1 ? 'your one step was' : `your ${this.api.repeated} steps were`} repeated.`);
    this.api.repeated = 0;
  }

  private async load() {
    this.recordProblem.set('');
    try {
      const r = await this.api.lookup(this.series(), this.recordId());
      this.record.set(r);
      this.title.set(r.answer.title);
      this.date.set(r.answer.date);
      this.access.set(r.access);
    } catch (e) {
      this.record.set(undefined);
      this.recordProblem.set((e as Error).message);
    }
  }

  private showOutcome() {
    setTimeout(() => this.outcomeBox()?.nativeElement.focus());
  }

  private async work(job: () => Promise<void>) {
    this.busy.set(true);
    this.notice.set('');
    try {
      await job();
    } catch (e) {
      this.outcome.set({ done: false, headline: (e as Error).message, steps: [] });
      this.showOutcome();
    } finally {
      this.busy.set(false);
    }
  }
}
