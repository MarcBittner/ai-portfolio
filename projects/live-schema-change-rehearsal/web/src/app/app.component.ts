import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom, type Observable } from 'rxjs';
import type { Finding, Mode, Options, Plan, Release, Result, Sample, Step } from './types';
import * as view from './view';

type Script = 'written' | 'plan';

@Component({ selector: 'app-root', imports: [FormsModule], templateUrl: './app.component.html' })
export class AppComponent {
  private readonly http = inject(HttpClient);
  private defaults!: Options;
  private latest = 0;
  private planEdited = false;

  private stalePlan = false;

  readonly view = view;
  readonly wide = window.innerWidth > 600;
  readonly samples = signal<Sample[]>([]);
  readonly sampleId = signal('');
  readonly release = signal<Release | null>(null);
  readonly options = signal<Options | null>(null);
  readonly plan = signal<Plan | null>(null);
  readonly shown = signal<Script>('written');
  readonly results = signal<Partial<Record<Script, Result>>>({});
  readonly openStep = signal<number | null>(null);
  readonly editing = signal(false);
  readonly edited = signal(false);
  readonly busy = signal('');
  readonly error = signal('');

  readonly result = computed(() => this.results()[this.shown()] ?? null);
  readonly script = computed(() => this.shown() === 'plan' ? this.plan()?.script ?? '' : this.release()?.migration ?? '');
  readonly phases = computed(() => view.phases(this.script()));
  readonly tables = computed(() => this.options() ? view.rowTables(this.options()!, this.result()) : []);
  readonly rows = computed(() => {
    const [result, options] = [this.result(), this.options()];
    if (!result || !options) return [];
    return result.steps.map((step, i) => ({
      step,
      line: view.firstLine(step.sql),
      lock: view.strongestLock(step),
      old: view.versionCell(step, result.steps, 'old', options),
      new: view.versionCell(step, result.steps, 'new', options),
      opensAfter: step.afterRollout && !result.steps[i - 1]?.afterRollout,
      joined: step.inTransaction && result.steps.some(s => s.unit === step.unit && s.index !== step.index),
      flagged: result.findings.some(f => f.step !== null && step.index >= f.step && step.index <= (f.lastStep ?? f.step)),
    }));
  });

  constructor() { void this.reset(); }

  async reset() {
    try {
      const data = await firstValueFrom(this.http.get<{ samples: Sample[]; defaults: Options }>('api/samples'));
      this.defaults = data.defaults;
      this.samples.set(data.samples);
      await this.choose(data.samples[0].id);
    } catch (e) { this.fail(e); }
  }

  async choose(id: string) {
    const sample = this.samples().find(s => s.id === id)!;
    this.sampleId.set(id);
    this.release.set({ ...sample.release });
    this.options.set({ ...this.defaults, rows: { ...sample.rows } });
    this.forget();
    this.editing.set(false);
    await this.rehearse();
  }

  edit(field: keyof Release, value: string) {
    this.release.update(r => ({ ...r!, [field]: value }));
    this.edited.set(true);
    // The plan was written for the old text, unless the reader has taken it over.
    if (!this.planEdited) this.stalePlan = true;
  }

  editPlan(script: string) {
    this.plan.update(p => ({ ...p!, script }));
    this.planEdited = true;
    this.edited.set(true);
  }

  async rehearseEdited() {
    if (this.shown() === 'written') this.forget();
    else if (this.stalePlan && !this.planEdited) return this.buildPlan();
    await this.rehearse();
  }

  async setOption(change: Partial<Options>) {
    this.options.update(o => ({ ...o!, ...change }));
    // The other script was judged with the old numbers. The one on screen stays, dimmed, until its new answer is here.
    const shown = this.shown();
    this.results.update(r => ({ [shown]: r[shown] }));
    // Batch size and lock_timeout in the plan come from these numbers.
    if (!this.planEdited) {
      if (shown === 'plan') return this.buildPlan();
      this.plan.set(null);
    }
    await this.rehearse();
  }


  rowsOf(table: string) { return this.options()!.rows[table] ?? this.result()?.rehearsalRows[table] ?? 0; }

  setMode(mode: Mode) { return this.setOption({ mode }); }

  setNumber(key: Exclude<keyof Options, 'rows' | 'mode'>, event: Event) {
    const value = this.typed(event, this.options()![key]);
    return value === null ? undefined : this.setOption({ [key]: value });
  }

  setRows(table: string, event: Event) {
    const rows = this.typed(event, this.rowsOf(table));
    return rows === null ? undefined : this.setOption({ rows: { ...this.options()!.rows, [table]: Math.round(rows) } });
  }

  /** An empty field would count as 0 rows or 0 seconds and turn a No into a Yes, so the last number comes back. */
  private typed(event: Event, before: number): number | null {
    const field = event.target as HTMLInputElement;
    if (Number.isFinite(field.valueAsNumber)) return field.valueAsNumber;
    field.value = String(before);
    return null;
  }

  async show(script: Script) {
    if (this.edited()) this.results.set({});
    if (script === 'plan' && (!this.plan() || (this.stalePlan && !this.planEdited))) return this.buildPlan();
    this.shown.set(script);
    this.openStep.set(null);
    if (!this.result()) await this.rehearse();
  }

  async buildPlan() {
    const plan = await this.call('Building the safe plan', () =>
      this.http.post<Plan>('api/plan', { release: this.release(), options: this.options() }));
    if (!plan) {
      if (this.error()) this.results.set({});
      return;
    }
    this.plan.set(plan);
    this.planEdited = this.stalePlan = false;
    this.shown.set('plan');
    await this.rehearse();
  }

  async rehearse(cutAt?: number) {
    const shown = this.shown();
    const release = { ...this.release()!, migration: this.script() };
    const result = await this.call(cutAt ? `Cutting the connection at step ${cutAt}` : 'Rehearsing on a scratch PostgreSQL', () =>
      this.http.post<Result>('api/rehearse', { release, options: this.options(), cutAt }));
    if (!result) {
      if (this.error()) this.results.update(r => ({ ...r, [shown]: undefined }));
      return;
    }
    this.results.update(r => ({ ...r, [shown]: result }));
    this.edited.set(false);
    this.openStep.set(cutAt ?? null);
    if (result.cut) this.scrollTo('cut', 'start');
  }

  toggle(step: Step) { this.openStep.update(open => open === step.index ? null : step.index); }

  goTo(finding: Finding) {
    if (finding.step === null) return;
    this.openStep.set(finding.step);
    this.scrollTo(`step-${finding.step}`, 'center');
  }

  private scrollTo(id: string, block: ScrollLogicalPosition) {
    setTimeout(() => document.getElementById(id)?.scrollIntoView({ block, behavior: 'smooth' }));
  }

  downloadSql(phase: 'before' | 'after') {
    this.save(phase === 'before' ? '1-before-rollout.sql' : '2-after-rollout.sql', this.phases()[phase]!);
  }

  async downloadEf() {
    const text = await this.call('Writing the EF Core migration', () =>
      this.http.post('api/ef-migration', { migration: this.script() }, { responseType: 'text' }));
    if (text) this.save('Migrations.cs', text);
  }

  private save(name: string, text: string) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    link.download = name;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  private forget() {
    this.plan.set(null);
    this.planEdited = this.stalePlan = false;
    this.shown.set('written');
    this.results.set({});
    this.openStep.set(null);
  }

  /** Only the newest request may change the screen; an older answer that arrives late is dropped. */
  private async call<T>(what: string, request: () => Observable<T>): Promise<T | null> {
    const ticket = ++this.latest;
    this.busy.set(what);
    this.error.set('');
    try {
      const answer = await firstValueFrom(request());
      return ticket === this.latest ? answer : null;
    } catch (e) {
      if (ticket === this.latest) this.fail(e);
      return null;
    } finally {
      if (ticket === this.latest) this.busy.set('');
    }
  }

  private fail(e: unknown) {
    let body = e instanceof HttpErrorResponse ? e.error : null;
    if (typeof body === 'string') { try { body = JSON.parse(body); } catch { body = null; } }
    this.error.set(body?.error ?? 'The server did not answer. Try again in a few seconds.');
  }
}
