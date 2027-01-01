import { Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { Api, Fault, Incident } from './api';
import { LagGraph } from './lag-graph';
import { pretty, repairLabel, Verdict, verdict, whyNot } from './words';

const KEY = 'lab-incident';

export const TOUR = [
  { target: 'verdict', text: 'Results from a made-up lab go through a queue to a program that stores them. This box says where they stopped.' },
  { target: 'graph', text: 'Each line is one lane of the queue. A line that climbs is work piling up: results the care team does not have.' },
  { target: 'repair', text: 'This button repairs the cause that was found, then counts every message to show that none is lost or stored twice.' },
  { target: 'break', text: 'Now choose another fault and press Break it. The cause and the repair are worked out again.' },
];

@Component({
  selector: 'app-root',
  imports: [LagGraph],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  private readonly api = inject(Api);

  protected readonly incident = signal<Incident | null>(null);
  protected readonly busy = signal('');
  protected readonly notice = signal('');
  protected readonly working = signal(false);
  protected readonly fault = signal<Fault>('CONSUMER_DIES');
  protected readonly tour = signal<number | null>(null);
  protected readonly steps = TOUR;

  protected readonly verdict = computed<Verdict>(() =>
    this.busy()
      ? { tone: 'busy', headline: 'Waiting for a free place', detail: 'This page tries again every five seconds.' }
      : verdict(this.incident()),
  );
  protected readonly label = computed(() => repairLabel(this.incident()));
  protected readonly whyNot = computed(() => whyNot(this.incident()));
  protected readonly body = computed(() => pretty(this.incident()?.record?.body ?? null));
  protected readonly target = computed(() => (this.tour() === null ? '' : TOUR[this.tour()!].target));

  private session: string | null = sessionStorage.getItem(KEY);
  private wanted: Fault = 'BAD_RECORD';
  private generation = 0;
  private timer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    inject(DestroyRef).onDestroy(() => clearTimeout(this.timer));
    void this.poll();
  }

  private async poll(): Promise<void> {
    const generation = this.generation;
    let wait = 1000;
    try {
      if (!this.working()) {
        if (!this.session) {
          await this.open(this.wanted);
          wait = this.session ? 500 : 5000;
        } else {
          const found = await this.api.incident(this.session);
          if (generation === this.generation) {
            if (found) {
              this.incident.set(found);
              this.notice.set('');
            } else {
              this.session = null;
              this.wanted = 'BAD_RECORD';
              sessionStorage.removeItem(KEY);
              wait = 100;
            }
          }
        }
      }
    } catch {
      this.notice.set('The server does not answer. Trying again.');
      wait = 3000;
    }
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.poll(), wait);
  }

  private async open(fault: Fault): Promise<void> {
    this.generation++;
    this.wanted = fault;
    const opened = await this.api.open(fault, this.session);
    this.busy.set(opened.busy ?? '');
    this.session = opened.session;
    this.incident.set(null);
    if (opened.session) {
      sessionStorage.setItem(KEY, opened.session);
    } else {
      sessionStorage.removeItem(KEY);
    }
  }

  private async act(action: () => Promise<void>): Promise<void> {
    this.working.set(true);
    try {
      await action();
      this.notice.set('');
    } catch {
      this.notice.set('The server does not answer. Trying again.');
    } finally {
      this.working.set(false);
    }
  }

  protected repair(): Promise<void> {
    return this.act(async () => {
      this.generation++;
      const result = await this.api.repair(this.session!);
      this.incident.set(result);
    });
  }

  protected breakIt(): Promise<void> {
    return this.act(() => this.open(this.fault()));
  }

  protected reset(): Promise<void> {
    this.tour.set(null);
    this.fault.set('CONSUMER_DIES');
    return this.act(() => this.open('BAD_RECORD'));
  }

  protected choose(value: string): void {
    this.fault.set(value as Fault);
  }

  protected next(): void {
    const n = this.tour()! + 1;
    this.tour.set(n < TOUR.length ? n : null);
    if (n < TOUR.length) {
      setTimeout(() => document.getElementById(TOUR[n].target)?.scrollIntoView?.({ block: 'start' }));
    }
  }
}
