import { Component, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

const MAX_BYTES = 3_500_000;

@Component({
  selector: 'own-wafers',
  imports: [FormsModule],
  template: `
    <section class="own">
      <h2>Use my own wafers</h2>
      <p>One line per wafer, as CSV: <code>run, site, chamber, lot, started, in_training, fault, notebook_score,
        product_score, limits_alarm</code>. Scores run from 0 to 1, yes is 1 and no is 0. Leave <code>fault</code> empty
        if nobody checked the wafer. The file is judged and not stored.</p>
      <p><a href="/api/sample-file?split=lots&amp;build=rc1" download="scored-wafers.csv">Download sample file</a></p>
      <div class="fields">
        <label>CSV file <input type="file" accept=".csv,text/csv,text/plain" (change)="pick($event)"></label>
        <label>Alarm level the model was released with
          <input type="number" min="0.01" max="0.99" step="0.01" [(ngModel)]="level"></label>
      </div>
      <label>Or paste the lines here
        <textarea rows="5" wrap="off" spellcheck="false" [ngModel]="pasted()" (ngModelChange)="pasted.set($event); file.set(null)"></textarea></label>
      @if (file(); as f) { <p role="status">Ready: {{ f.name }}, {{ f.lines }} lines.</p> }
      @if (problem() || error()) { <p class="error" role="alert">{{ problem() || error() }}</p> }
      <div class="row">
        <button type="button" class="primary" [disabled]="busy()" (click)="send()">Judge these wafers</button>
        <button type="button" (click)="closed.emit()">Close</button>
      </div>
    </section>`,
})
export class OwnWafers {
  readonly error = input('');
  readonly busy = input(false);
  readonly use = output<{ csv: string; name: string; level: number }>();
  readonly closed = output<void>();
  readonly pasted = signal('');
  /** Kept out of the text field: a browser takes very long to lay out thousands of lines there. */
  readonly file = signal<{ name: string; text: string; lines: number } | null>(null);
  readonly problem = signal('');
  level: number | null = 0.5;

  async pick(event: Event): Promise<void> {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    if (file.size > MAX_BYTES) {
      this.problem.set('The file is larger than 3.5 MB. Send fewer weeks or fewer sites.');
      return;
    }
    this.problem.set('');
    const text = await file.text();
    this.pasted.set('');
    this.file.set({ name: file.name, text, lines: text.trim() ? text.trim().split('\n').length : 0 });
  }

  send(): void {
    const csv = this.file()?.text ?? this.pasted();
    if (!csv.trim()) return this.problem.set('Choose a file or paste some lines first.');
    if (csv.length > MAX_BYTES) return this.problem.set('That is more than 3.5 MB. Send fewer weeks or fewer sites.');
    if (this.level === null || this.level < 0.01 || this.level > 0.99) {
      return this.problem.set('The alarm level must be from 0.01 to 0.99.');
    }
    this.problem.set('');
    this.use.emit({ csv, name: this.file()?.name ?? 'pasted wafers', level: this.level });
  }
}
