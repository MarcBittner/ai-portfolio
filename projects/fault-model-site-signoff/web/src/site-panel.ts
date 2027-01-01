import { Component, computed, effect, input, output, signal, untracked } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { fieldNote, Note, Question, Setting, Site } from './api';
import { CostChart } from './cost-chart';
import { TracePanel } from './trace-panel';
import { money, VERDICTS } from './view';

@Component({
  selector: 'site-panel',
  imports: [CostChart, DecimalPipe, FormsModule, TracePanel],
  templateUrl: './site-panel.html',
})
export class SitePanel {
  readonly site = input.required<Site>();
  readonly question = input.required<Question>();
  readonly releaseLevel = input.required<number>();
  readonly fromSample = input.required<boolean>();
  readonly setting = output<Setting>();
  readonly back = output<void>();
  readonly verdicts = VERDICTS;
  readonly marks = { pass: '✓', fail: '✕', open: '?' } as const;
  readonly stateNames = { pass: 'Passed', fail: 'Failed', open: 'Too early' } as const;
  readonly money = money;
  /** What the visitor typed, shown at once; the judged site follows a moment later. */
  readonly draft = signal<Setting | null>(null);
  readonly shown = computed(() => this.draft() ?? this.site().setting);
  readonly run = signal<string | null>(null);
  readonly note = signal<Note | null>(null);
  readonly noteBusy = signal(false);
  readonly problem = signal('');
  readonly copied = signal('');

  constructor() {
    const name = computed(() => this.site().site);
    effect(() => { name(); untracked(() => this.run.set(null)); });
    effect(() => {
      this.site();
      untracked(() => { this.draft.set(null); this.note.set(null); this.copied.set(''); });
    });
  }

  change(key: keyof Setting, value: number | null): void {
    const [low, high] = key === 'level' ? [0.01, 0.99] : [0, 1_000_000];
    if (value === null || !Number.isFinite(value) || value < low || value > high) {
      this.problem.set(key === 'level' ? 'The alarm level must be from 0.01 to 0.99.' : 'Write an amount from 0 to 1,000,000.');
      return;
    }
    this.problem.set('');
    const next = { ...this.shown(), [key]: value };
    this.draft.set(next);
    this.setting.emit(next);
  }

  async write(): Promise<void> {
    const asked = this.site();
    this.noteBusy.set(true);
    try {
      const note = await fieldNote(this.question(), asked.site);
      if (asked === this.site()) this.note.set(note);
    } catch (e) {
      this.problem.set((e as Error).message);
    } finally {
      this.noteBusy.set(false);
    }
  }

  async copy(note: Note): Promise<void> {
    try {
      await navigator.clipboard.writeText([note.site, ...note.orders, '', note.explanation].join('\n'));
      this.copied.set('Copied.');
    } catch {
      this.copied.set('This browser did not allow copying. Select the text instead.');
    }
  }
}
