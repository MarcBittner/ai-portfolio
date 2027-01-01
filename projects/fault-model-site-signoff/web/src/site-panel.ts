import { Component, computed, effect, input, output, signal, untracked } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { fieldNote, Note, Question, Setting, Site } from './api';
import { CostChart } from './cost-chart';
import { TracePanel } from './trace-panel';
import { money, VERDICTS } from './view';

/** A price field can be empty or wrong while the visitor types. */
type Draft = { level: number; false_stop_cost: number | null; missed_wafer_cost: number | null };
const isCost = (x: number | null): x is number => x !== null && x >= 0 && x <= 1_000_000;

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
  readonly draft = signal<Draft | null>(null);
  readonly shown = computed<Draft>(() => this.draft() ?? this.site().setting);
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
      untracked(() => { this.draft.set(null); this.problem.set(''); this.note.set(null); this.copied.set(''); });
    });
  }

  change(key: keyof Setting, value: number | null): void {
    const next = { ...this.shown(), [key]: value } as Draft;
    this.draft.set(next);
    const { level, false_stop_cost, missed_wafer_cost } = next;
    if (!isCost(false_stop_cost) || !isCost(missed_wafer_cost)) {
      this.problem.set('Write an amount from 0 to 1,000,000. Until then the old amount counts.');
      return;
    }
    this.problem.set('');
    this.setting.emit({ level, false_stop_cost, missed_wafer_cost });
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
