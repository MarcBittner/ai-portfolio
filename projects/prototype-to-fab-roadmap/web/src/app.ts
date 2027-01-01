import { Component, computed, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { type Advice, type Change, type Item, type Look, type Note, type Plan, post, type Tables } from './api';
import * as view from './view';

const KEY = 'prototype-to-fab-roadmap';

@Component({ selector: 'app-root', imports: [FormsModule], templateUrl: './app.html' })
export class App {
  readonly v = view;
  readonly look = signal<Look | null>(null);
  readonly advice = signal<Advice | null>(null);
  readonly busy = signal(false);
  readonly fault = signal('');
  readonly adviceFault = signal('');
  readonly changes = signal<Change[]>([]);
  readonly most = signal(3);
  readonly open = signal('');
  readonly note = signal<Note | null>(null);
  readonly noteBusy = signal(false);
  readonly copied = signal('');
  readonly tables = signal<Tables | null>(null);
  readonly tableFault = signal('');
  readonly tableDone = signal('');
  readonly weeks = computed(() => Array.from({ length: (this.look()?.days ?? 0) / 5 }, (_, i) => i + 1));
  readonly models = computed(() => this.look()?.items.filter((i) => !i.paused && i.steps.some((s) => s.kind === 'Validate')) ?? []);
  readonly stopped = computed(() => this.look()?.items.some((i) => i.paused) ?? false);

  failing = '';
  failDays = 8;
  absent = '';
  awayDays = 10;
  freezeOne = 6;
  freezeTwo = 12;
  lateShare: number | null = 50;
  private plan: Plan | null = null;
  private turn = 0;

  constructor() {
    const kept = view.restore(this.stored());
    this.plan = kept.plan;
    this.most.set(kept.most);
    void this.show(kept.plan, kept.changes).then((ok) => {
      if (!ok && (kept.plan || kept.changes.length) && !this.look()) void this.reset();
    });
  }

  change(next: Change) {
    return this.show(this.plan, view.add(this.changes(), next));
  }

  takeAll() {
    const steps = this.advice()?.advice.steps ?? [];
    return this.show(this.plan, [...this.changes(), ...steps.map((s) => s.change)]);
  }

  undo() {
    return this.show(this.plan, this.changes().slice(0, -1));
  }

  async reset() {
    this.most.set(3);
    this.open.set('');
    this.tables.set(null);
    this.tableFault.set('');
    this.tableDone.set('');
    this.failDays = 8;
    this.awayDays = 10;
    this.failing = ''; // the guided path starts with the first model again
    this.absent = '';
    await this.show(null, []);
  }

  fewer(most: number) {
    this.most.set(Number(most));
    this.store();
    void this.advise(++this.turn);
  }

  cost(item: Item, field: HTMLInputElement) {
    const cost = field.valueAsNumber;
    if (cost === item.cost) return;
    if (!(cost >= 0 && cost <= 100_000)) {
      this.fault.set('The cost of a miss must be a number from 0 to 100000, in thousand dollars.');
      field.value = String(item.cost);
      return;
    }
    void this.change({ type: 'cost', item: item.name, cost });
  }

  async hand(item: Item, step: string, field: HTMLSelectElement) {
    if (!(await this.change({ type: 'hand', item: item.name, step, to: field.value }))) {
      field.value = item.steps.find((s) => s.kind === step)?.owner ?? '';
    }
  }

  async fail() {
    await this.change({ type: 'fail', item: this.failing, days: Number(this.failDays) || 0 });
    this.toTop();
  }

  async away() {
    await this.change({ type: 'away', person: this.absent, days: Math.round(Number(this.awayDays) || 0) });
    this.toTop();
  }

  async write() {
    this.noteBusy.set(true);
    this.fault.set('');
    this.copied.set('');
    const turn = this.turn;
    try {
      const note = await post<Note>('note', this.ask());
      if (turn === this.turn) this.note.set(note);
    } catch (e) {
      this.fault.set((e as Error).message);
    }
    this.noteBusy.set(false);
  }

  async copy() {
    const note = this.note();
    if (!note) return;
    try {
      await navigator.clipboard.writeText([note.explanation, '', ...note.lines].join('\n'));
      this.copied.set('Copied.');
    } catch {
      this.copied.set('This browser does not allow copying. Select the text instead.');
    }
  }

  async fill() {
    this.fault.set('');
    this.tableFault.set('');
    this.tableDone.set('');
    try {
      this.tables.set(await post<Tables>('export', this.ask()));
      const look = this.look();
      if (look) [this.freezeOne, this.freezeTwo, this.lateShare] = [...look.freezes, Math.round(look.late_share * 100)];
    } catch (e) {
      this.tableFault.set((e as Error).message);
    }
  }

  edit(part: keyof Tables, text: string) {
    this.tables.update((t) => t && { ...t, [part]: text });
  }

  async use() {
    this.fault.set('');
    this.tableFault.set('');
    this.tableDone.set('');
    try {
      const { plan } = await post<{ plan: Plan }>('import', {
        ...this.tables(), freezes: [Number(this.freezeOne), Number(this.freezeTwo)], late_share: this.lateShare === null ? null : this.lateShare / 100,
      });
      if (await this.show(plan, [])) {
        this.tableDone.set('Your roadmap is on the page now.');
        this.toTop();
      } else this.tableFault.set(this.fault());
    } catch (e) {
      this.tableFault.set((e as Error).message);
    }
  }

  /** The answer to these buttons stands at the top of the page, above where they were pressed. */
  private toTop() {
    scrollTo({ top: 0, behavior: 'smooth' });
  }

  private ask(plan = this.plan, changes = this.changes()) {
    return { plan, changes, most: this.most() };
  }

  /** Shows a roadmap. A change that is refused leaves the page as it was. */
  private async show(plan: Plan | null, changes: Change[]): Promise<boolean> {
    if (this.busy()) return false;
    this.busy.set(true);
    this.fault.set('');
    try {
      const look = await post<Look>('look', this.ask(plan, changes));
      this.plan = plan;
      this.changes.set(changes);
      this.look.set(look);
      this.note.set(null);
      this.store();
      const models = this.models();
      if (!models.some((m) => m.name === this.failing)) this.failing = models[0]?.name ?? '';
      if (!look.people.some((p) => p.name === this.absent)) this.absent = look.people[0]?.name ?? '';
      void this.advise(++this.turn);
      return true;
    } catch (e) {
      this.fault.set((e as Error).message);
      return false;
    } finally {
      this.busy.set(false);
    }
  }

  async advise(turn = ++this.turn) {
    this.advice.set(null);
    this.adviceFault.set('');
    try {
      const advice = await post<Advice>('advice', this.ask());
      if (turn === this.turn) this.advice.set(advice);
    } catch (e) {
      if (turn === this.turn) this.adviceFault.set((e as Error).message);
    }
  }

  private stored() {
    try { return sessionStorage.getItem(KEY); } catch { return null; }
  }

  private store() {
    try {
      sessionStorage.setItem(KEY, JSON.stringify(this.ask()));
    } catch { /* A full or blocked store only costs the reload. */ }
  }
}
