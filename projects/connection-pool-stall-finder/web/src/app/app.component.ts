import { Component, computed, ElementRef, inject, signal } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { INCIDENTS, Row } from './incidents';

interface Span { from: number; to: number; }
interface Lane { name: string; outcome: 'answered' | 'refused' | 'failed'; from: number; to: number; waits: Span[]; holds: Span[]; }
interface Reading {
  cause: string; title: string; says: string; fix: string; threads: number; waiting: number; holding: number;
  where: string; transaction: string; holders: { thread: string; state: string; work: string; line: string }[];
}
interface Result {
  requests: number; pool: number; answered: number; failed: number; slowestMs: number; pages: number; pagesFailed: number;
  wrong: number; longestMs: number; lanes: Lane[]; dump: string; dumpAtMs: number; active: number; waiting: number;
  reading: Reading | null; paper: { answered: number | null; needed: number };
}

type Load = Record<'requests' | 'checkMs' | 'pool' | 'timeoutMs', number | null>;

/** The same limits as LoadRequest.java. */
const LIMITS: Record<keyof Load, [string, number, number]> = {
  requests: ['Requests at once', 1, 40], pool: ['Connections in the pool', 1, 45],
  timeoutMs: ['The wait limit', 250, 3000], checkMs: ['The credit check', 50, 1500],
};
const DUMP_LIMIT = 2_000_000;

const SAMPLE = { requests: 20, checkMs: 600, pool: 4, timeoutMs: 1000 };

@Component({ selector: 'app-root', imports: [FormsModule, NgTemplateOutlet], templateUrl: './app.component.html' })
export class AppComponent {
  readonly incidents = INCIDENTS;
  readonly incident = signal(INCIDENTS[0]);
  readonly load = signal<Load>({ ...SAMPLE });
  /** What stands in the form. It becomes the load when it is run, so that the results always fit the load shown. */
  readonly draft = signal<Load>({ ...SAMPLE });
  readonly loadError = signal('');
  readonly bigger = signal(0);
  readonly results = signal<Record<string, Result>>({});
  readonly shown = signal('');
  readonly running = signal('');
  readonly error = signal('');
  readonly row = computed(() => this.incident().rows.find(r => r.id === this.shown()) ?? this.incident().rows[0]);
  readonly result = computed<Result | undefined>(() => this.results()[this.shown()]);
  readonly doubled = computed(() => (this.load().requests ?? 40) * 2 <= 40);

  pasted = '';
  readonly reading = signal<Reading | null>(null);
  readonly pasteError = signal('');
  readonly readingNow = signal(false);
  private readonly page = inject<ElementRef<HTMLElement>>(ElementRef);

  /** Answers that belong to an earlier choice are dropped. */
  private turn = 0;
  private beforeDoubling: number | null = null;

  constructor() {
    void this.start();
  }

  reset(): void {
    this.setLoad({ ...SAMPLE });
    this.paste('');
    this.incident.set(INCIDENTS[0]);
    void this.start();
  }

  choose(id: string): void {
    this.incident.set(INCIDENTS.find(i => i.id === id)!);
    this.setLoad({ ...this.load(), requests: this.beforeDoubling ?? this.load().requests });
    void this.start();
  }

  set(key: keyof Load, value: number | null): void {
    this.draft.update(l => ({ ...l, [key]: value }));
  }

  private setLoad(load: Load): void {
    this.load.set(load);
    this.draft.set(load);
    this.loadError.set('');
  }

  runDraft(): void {
    const draft = this.draft();
    const wrong = (Object.keys(LIMITS) as (keyof Load)[]).find(k => !(Number.isInteger(draft[k]) && draft[k]! >= LIMITS[k][1] && draft[k]! <= LIMITS[k][2]));
    if (wrong) {
      const [name, low, high] = LIMITS[wrong];
      this.loadError.set(`${name} must be a whole number from ${low} to ${high}.`);
      return;
    }
    this.setLoad(draft);
    void this.start();
    this.toResult();
  }

  show(row: Row): void {
    this.shown.set(row.id);
    this.toResult();
  }

  toFix(click: Event): void {
    click.preventDefault();
    this.page.nativeElement.querySelector('#fix')?.scrollIntoView();
  }

  private toResult(): void {
    this.page.nativeElement.querySelector('#run')?.scrollIntoView();
  }

  /** Runs the service as it is now with the chosen load, and sizes the bigger pool for that load. */
  async start(): Promise<void> {
    this.beforeDoubling = null;
    this.clear();
    this.bigger.set(0);
    await this.run(this.incident().rows[0], this.turn);
  }

  async runOne(row: Row): Promise<void> {
    await this.run(row, ++this.turn);
  }

  async runAll(): Promise<void> {
    const turn = ++this.turn;
    for (const row of this.incident().rows) {
      if (turn !== this.turn || !(await this.run(row, turn))) return;
    }
  }

  /** The bigger pool stays as it was sized for the load before. */
  async twice(): Promise<void> {
    this.clear();
    this.beforeDoubling = this.load().requests;
    this.setLoad({ ...this.load(), requests: (this.load().requests ?? 0) * 2 });
    await this.runAll();
  }

  private clear(): void {
    this.turn++;
    this.results.set({});
    this.shown.set('');
    this.error.set('');
  }

  private async run(row: Row, turn: number): Promise<boolean> {
    this.running.set(row.id);
    this.error.set('');
    const pool = row.bigger ? this.bigger() : this.load().pool;
    const answer = await this.post<Result>('/api/runs', 'application/json',
      JSON.stringify({ ...this.load(), pool, version: row.version }));
    if (turn !== this.turn) return false;
    this.running.set('');
    if (typeof answer === 'string') {
      this.error.set(answer);
      return false;
    }
    if (!this.bigger()) this.bigger.set(Math.max(answer.paper.needed, answer.pool));
    this.results.update(r => ({ ...r, [row.id]: answer }));
    this.shown.set(row.id);
    return true;
  }

  /** A finding belongs to the text it was read from, so it goes when the text changes. */
  paste(text: string): void {
    this.pasted = text;
    this.reading.set(null);
    this.pasteError.set('');
  }

  async read(): Promise<void> {
    const text = this.pasted;
    this.paste(text);
    if (new Blob([text]).size > DUMP_LIMIT) return this.pasteError.set('This text is larger than 2 MB. Keep the threads of one dump.');
    this.readingNow.set(true);
    const answer = await this.post<Reading>('/api/dumps', 'text/plain', text);
    this.readingNow.set(false);
    if (text !== this.pasted) return;
    if (typeof answer === 'string') this.pasteError.set(answer);
    else this.reading.set(answer);
  }

  async file(input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    if (!file) return;
    if (file.size > DUMP_LIMIT) {
      this.paste('');
      this.pasteError.set('This file is larger than 2 MB. Keep the threads of one dump.');
    } else {
      this.paste(await file.text());
      await this.read();
    }
    input.value = '';
  }

  private async post<T>(path: string, type: string, body: string): Promise<T | string> {
    try {
      const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': type }, body });
      const json = await r.json();
      return r.ok ? json as T : json.error ?? 'The server could not do this.';
    } catch {
      return 'The server did not answer. Try again in a few seconds.';
    }
  }

  code(row: Row): string {
    return row.code.replace('{pool}', String(this.bigger()));
  }

  seconds(ms: number): string {
    return (ms / 1000).toFixed(1) + ' s';
  }

  left(s: Span, r: Result): number {
    return 100 * s.from / r.longestMs;
  }

  width(s: Span, r: Result): number {
    return Math.max(100 * (s.to - s.from) / r.longestMs, 0.4);
  }

  ticks(r: Result): number[] {
    const step = r.longestMs > 2500 ? 1000 : r.longestMs > 1000 ? 500 : 200;
    return Array.from({ length: Math.floor(r.longestMs / step) + 1 }, (_, i) => i * step);
  }

  verdict(r: Result): string {
    if (r.failed || r.pagesFailed) return 'Still stalls';
    return r.wrong ? 'Fast, but wrong' : 'Holds';
  }
}
