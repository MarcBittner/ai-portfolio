import { Component, effect, input, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Build, Scores, scoreTrace, Split, Wafer, wafer } from './api';
import { parseTrace } from './view';

const W = 260, H = 84;

@Component({
  selector: 'trace-panel',
  imports: [DecimalPipe, FormsModule],
  template: `
    @if (problem()) { <p class="error" role="alert">{{ problem() }}</p> }
    @if (wafer(); as w) {
      <div class="trace">
        <h3>Wafer {{ w.run }}, chamber {{ w.chamber }}</h3>
        <p>The notebook scores it <b>{{ scores()!.notebook_score | number: '1.2-2' }}</b>, the product
          <b>{{ scores()!.product_score | number: '1.2-2' }}</b>. An alarm starts at {{ level() | number: '1.2-2' }}.
          In the sample this wafer is {{ w.fault ? 'faulty' : 'good' }}. {{ gaps() ? gaps() + ' samples are missing from each sensor.' : '' }}</p>
        <div class="sensors">
          @for (f of scores()!.features; track f.sensor; let i = $index) {
            <div>
              <b>{{ f.sensor }}</b>, {{ f.unit }}
              <svg preserveAspectRatio="none" [attr.viewBox]="'0 0 ${W} ${H}'" role="img" [attr.aria-label]="f.sensor + ', twenty samples. The values are in the field below.'">
                @for (g of missing(i); track g) { <rect class="gap" [attr.x]="g * 13" y="0" width="12" height="${H}" /> }
                @for (d of lines(i); track $index) { <polyline [attr.points]="d" /> }
              </svg>
              <label>20 samples, separated by commas
                <textarea rows="3" spellcheck="false" [ngModel]="texts()[i]" (ngModelChange)="edit(i, $event)"></textarea></label>
              <div class="scroll"><table>
                <thead><tr><th></th>@for (n of f.names; track n) { <th>{{ n }}</th> }</tr></thead>
                <tbody>
                  <tr><td>Notebook</td>@for (v of f.notebook; track $index) { <td>{{ v }}</td> }</tr>
                  <tr><td>Product {{ build() }}</td>@for (v of f.product; track $index) { <td [class.differs]="far(v, f.notebook[$index])">{{ v }}</td> }</tr>
                </tbody>
              </table></div>
            </div>
          }
        </div>
        <p class="hint">Shaded: missing samples. Red: the product's number is not the notebook's. Change a sample, or empty its place, and score again.</p>
        <div class="row">
          <button type="button" class="primary" [disabled]="busy()" (click)="score()">Score this trace both ways</button>
          <button type="button" [disabled]="busy()" (click)="load()">Put the wafer back</button>
        </div>
      </div>
    }`,
})
export class TracePanel {
  readonly run = input.required<string>();
  readonly split = input.required<Split>();
  readonly build = input.required<Build>();
  readonly level = input.required<number>();
  readonly wafer = signal<Wafer | null>(null);
  readonly scores = signal<Scores | null>(null);
  readonly values = signal<(number | null)[][]>([]);
  readonly texts = signal<string[]>([]);
  readonly problem = signal('');
  readonly busy = signal(false);
  private asked = 0;

  constructor() {
    effect(() => { this.run(); this.split(); this.build(); void this.load(); });
  }

  async load(): Promise<void> {
    await this.fetching(wafer(this.run(), this.split(), this.build()), w => {
      this.wafer.set(w);
      this.values.set(w.values);
      this.texts.set(w.values.map(v => v.map(x => x ?? '').join(', ')));
    });
  }

  async score(): Promise<void> {
    const values: (number | null)[][] = [];
    for (const [i, text] of this.texts().entries()) {
      const read = parseTrace(text, 20);
      if (typeof read === 'string') return this.problem.set(`${this.scores()!.features[i].sensor}: ${read}`);
      values.push(read);
    }
    await this.fetching(scoreTrace(this.wafer()!.chamber, this.split(), this.build(), values), () => this.values.set(values));
  }

  private async fetching<T extends Scores>(answer: Promise<T>, then: (a: T) => void): Promise<void> {
    const mine = ++this.asked;
    this.busy.set(true);
    try {
      const a = await answer;
      if (mine !== this.asked) return;
      then(a);
      this.scores.set(a);
      this.problem.set('');
    } catch (e) {
      if (mine === this.asked) this.problem.set((e as Error).message);
    } finally {
      if (mine === this.asked) this.busy.set(false);
    }
  }

  edit(i: number, text: string): void { this.texts.update(t => t.map((x, k) => (k === i ? text : x))); }
  far(a: number, b: number): boolean { return Math.abs(a - b) > 0.02; }
  missing(i: number): number[] { return this.values()[i].flatMap((v, k) => (v === null ? [k] : [])); }
  gaps(): number { return Math.max(0, ...this.values().map((_, i) => this.missing(i).length)); }

  /** One line per unbroken stretch, so a gap stays a gap. */
  lines(i: number): string[] {
    const v = this.values()[i], known = v.filter((x): x is number => x !== null);
    const low = Math.min(...known), size = Math.max(...known) - low || 1;
    const out: string[][] = [[]];
    v.forEach((x, k) => {
      if (x === null) out.push([]);
      else out[out.length - 1].push(`${k * 13 + 6},${(H - 6 - ((x - low) / size) * (H - 12)).toFixed(1)}`);
    });
    return out.filter(s => s.length).map(s => s.join(' '));
  }
}
