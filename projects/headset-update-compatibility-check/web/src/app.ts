import { Component, computed, signal } from '@angular/core';
import { ClassView, Report, Update, call } from './api';
import { meaning, oldFirst, pretty } from './view';

const FIRST = 'rename-field';

@Component({ selector: 'app-root', templateUrl: './app.html' })
export class App {
  readonly pretty = pretty;
  readonly meaning = meaning;

  readonly updates = signal<Update[]>([]);
  readonly chosen = signal(FIRST);
  readonly report = signal<Report | null>(null);
  readonly run = signal<ClassView | null>(null);
  readonly headset = signal(5);
  readonly busy = signal(false);
  readonly error = signal('');
  readonly step = signal(0);
  private token = '';

  readonly replays = computed(() => oldFirst(this.report()?.replays ?? []));
  readonly older = computed(() => this.replays()[0]);

  readonly tour = [
    { at: 'top', text: "The answer at the top says an old headset would be refused. Choose 'Rename the field, and still accept the old name' and press 'Check this update'." },
    { at: 'class', text: "Press 'Start the class', then 'Drop its connection'. That headset now holds its results." },
    { at: 'class', text: "Press 'Bring it back'. It sends everything twice, and each result is counted once." },
    { at: 'class', text: "Press 'Send one result again with another score'. It is refused and listed for the instructor." },
  ];

  constructor() {
    void this.start();
  }

  private async start(): Promise<void> {
    await this.during(async () => this.updates.set(await call<Update[]>('/api/demo/updates')));
    await this.check();
  }

  async check(): Promise<void> {
    await this.during(async () => this.report.set(await call<Report>('/api/demo/check', { update: this.chosen() })));
  }

  async startClass(): Promise<void> {
    await this.during(async () => {
      const made = await call<{ token: string; view: ClassView }>('/api/demo/classes', { update: this.report()?.update ?? FIRST });
      this.token = made.token;
      this.run.set(await call<ClassView>(`/api/demo/classes/${made.view.classId}/start`, {}, this.token));
    });
  }

  async act(action: string): Promise<void> {
    const view = this.run();
    if (!view) return;
    await this.during(async () =>
      this.run.set(await call<ClassView>(`/api/demo/classes/${view.classId}/${action}`, { headset: this.headset() }, this.token)));
  }

  /** Why a button cannot be pressed now; empty when it can. */
  why(action: string): string {
    const view = this.run();
    if (!view) return action === 'start' ? '' : 'Start the class first.';
    return view.blocked[action] ?? '';
  }

  async reset(): Promise<void> {
    this.token = '';
    this.run.set(null);
    this.chosen.set(FIRST);
    this.headset.set(5);
    this.step.set(0);
    window.scrollTo({ top: 0 });
    await (this.updates().length ? this.check() : this.start());
  }

  go(step: number): void {
    this.step.set(step > this.tour.length ? 0 : step);
    const at = this.tour[step - 1]?.at;
    if (at) document.getElementById(at)?.scrollIntoView({ behavior: 'smooth' });
  }

  private async during(work: () => Promise<unknown>): Promise<void> {
    this.busy.set(true);
    this.error.set('');
    try {
      await work();
    } catch (e) {
      this.error.set(e instanceof Error ? e.message : 'Something went wrong.');
    } finally {
      this.busy.set(false);
    }
  }
}
