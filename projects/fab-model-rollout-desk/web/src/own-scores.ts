import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { OwnResult, call } from './api';
import { typed } from './view';

@Component({
  selector: 'own-scores',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Check your own scores</h2>
    <p>Paste one line per wafer from any detector that has a score and a limit. The same rules judge it. Nothing is stored.</p>
    <p class="hint">First line: <code>lot,wafer,set_up,bad,notebook_score,product_score,today_alarm</code>. Say <code>yes</code> in
      <code>set_up</code> for lots used in training. They are left out of the count.</p>
    <label for="csv">Wafer table</label>
    <textarea id="csv" rows="7" spellcheck="false" [ngModel]="csv()" (ngModelChange)="csv.set($event)"></textarea>
    <div class="row">
      <label>Alarm limit <input inputmode="decimal" [ngModel]="limit()" (ngModelChange)="limit.set($event)"></label>
      <label>False alarms accepted, % <input inputmode="decimal" [ngModel]="most()" (ngModelChange)="most.set($event)"></label>
      <label class="tick"><input type="checkbox" [ngModel]="keep()" (ngModelChange)="keep.set($event)"> Keep today’s limits on beside the model</label>
    </div>
    <div class="row">
      <button type="button" class="primary" [disabled]="busy()" (click)="check()">Check these scores</button>
      <button type="button" [disabled]="busy()" (click)="example()">Fill in an example</button>
    </div>
    @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
    @if (result(); as r) {
      <div class="result" role="status">
        <p><span class="badge" [class]="r.decision">{{ r.label }}</span> {{ r.means }}</p>
        <ul class="checks">
          @for (c of r.checks; track c.id) { <li [class.no]="!c.ok"><b>{{ c.ok ? '✓' : '✕' }} {{ c.name }}.</b> {{ c.text }}</li> }
        </ul>
        @if (r.skipped) { <p class="hint">{{ r.skipped }} set-up wafers were left out.</p> }
        @if (r.look.length) {
          <h3>Wafers to look at</h3>
          <div class="scroll"><table class="cards">
            <thead><tr><th>Lot</th><th>Wafer</th><th class="num">Notebook</th><th class="num">Product</th><th>Why</th></tr></thead>
            <tbody>@for (w of r.look; track $index) {
              <tr><td data-label="Lot">{{ w.lot }}</td><td data-label="Wafer">{{ w.wafer }}</td><td class="num" data-label="Notebook">{{ w.notebook }}</td>
                <td class="num" data-label="Product">{{ w.product }}</td><td class="wide">{{ w.why }}</td></tr>
            }</tbody>
          </table></div>
          @if (r.more) { <p class="hint">And {{ r.more }} more.</p> }
        }
      </div>
    }`,
})
export class OwnScores {
  csv = signal('');
  limit = signal('25.3');
  most = signal('2');
  keep = signal(false);
  busy = signal(false);
  error = signal('');
  result = signal<OwnResult | null>(null);

  private async run(work: () => Promise<void>) {
    this.busy.set(true);
    this.error.set('');
    this.result.set(null);
    try { await work(); } catch (e) { this.error.set((e as Error).message); } finally { this.busy.set(false); }
  }

  example() {
    return this.run(async () => {
      const e = await call<{ csv: string; limit: number }>('api/example');
      this.csv.set(e.csv);
      this.limit.set(String(e.limit));
    });
  }

  check() {
    return this.run(async () => {
      const limit = typed(String(this.limit()), 1e9), most = typed(String(this.most()), 100);
      if (!limit) throw new Error('The alarm limit must be a number above zero.');
      if (most === null) throw new Error('False alarms accepted must be a number from 0 to 100.');
      if (this.csv().length > 500_000) throw new Error('That is too much text. Send at most 5000 wafers.');
      this.result.set(await call<OwnResult>('api/own-scores', { csv: this.csv(), limit, max_false: most, keep_today: this.keep() }));
    });
  }
}
