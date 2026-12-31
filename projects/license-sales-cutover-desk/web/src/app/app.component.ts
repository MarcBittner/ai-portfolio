import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DecimalPipe } from '@angular/common';

interface Sale { id: number; product: string; born: string; residentSince: string; soldOn: string; boatFeet: number; veteran: boolean; agent: boolean; }
interface Charge { fee: number; agentFee: number; total: number; }
interface Row { sale: Sale; legacy: Charge; next: Charge; causes: string[]; }
interface Product { name: string; sales: number; differing: number; over: number; under: number; }
interface Report { sales: number; differing: number; over: number; under: number; products: Product[]; byCause: Record<string, number>; rows: Row[]; }
interface Replay { guarded: boolean; purchases: number; notices: number; licences: number; collected: number; posted: number; repeats: { ref: string; times: number; licences: number; posted: number; collected: number }[]; }
type Cause = 'age' | 'residency' | 'waived' | 'length';

@Component({
  selector: 'app-root',
  imports: [FormsModule, DecimalPipe],
  templateUrl: './app.component.html',
})
export class AppComponent {
  private http = inject(HttpClient);
  readonly causes: { key: Cause; title: string; why: string }[] = [
    { key: 'age', title: 'Age on the day of sale', why: 'The old system takes age on the day of sale. The first rewrite takes it on 1 March, when the season opens.' },
    { key: 'residency', title: '180 days counts as resident', why: 'The old system says 180 days or more. The first rewrite says more than 180.' },
    { key: 'waived', title: 'Waived means nothing to pay', why: 'A veteran pays nothing, agent fee included. The first rewrite still charges the agent fee.' },
    { key: 'length', title: 'A 16 foot boat is small', why: 'The old system says up to 16 feet. The first rewrite says under 16.' },
  ];
  readonly fixes: Record<Cause, boolean> = { age: false, residency: false, waived: false, length: false };
  readonly report = signal<Report | null>(null);
  readonly shown = signal(6);
  readonly failure = signal('');

  readonly moved = signal<string[]>([]);
  readonly moveAnswer = signal<{ ok: boolean; text: string } | null>(null);

  guarded = false;
  readonly replay = signal<Replay | null>(null);

  one = { product: 'fishing', born: '1961-05-20', residentSince: '2020-01-15', soldOn: '2026-06-10', boatFeet: '16', veteran: false, agent: true };
  readonly single = signal<Row | null>(null);
  readonly fieldErrors = signal<string[]>([]);

  readonly source = signal<{ legacy: string; next: string; ledger: string } | null>(null);

  readonly tour = [
    { at: 'parity', text: 'A licence system is being replaced while it keeps selling. 240 made-up sales are priced by the old code and the new code. Press the blue button in step 1.' },
    { at: 'fixes', text: 'Each difference is real money on somebody’s licence. Tick a fix and the count falls.' },
    { at: 'move', text: 'Move one product at a time. A product with any difference is refused. A moved one can be rolled back.' },
    { at: 'payments', text: 'Opening morning: the payment processor repeats some notices. Replay it without the guard, then with it.' },
    { at: 'single', text: 'Price a sale of your own. Both answers stand side by side.' },
    { at: 'code', text: 'The code and SQL that just ran can be read here.' },
  ];
  readonly step = signal(0);

  go(step: number) {
    document.querySelector('.marked')?.classList.remove('marked');
    this.step.set(step);
    if (step < 0) return;
    const target = document.getElementById(this.tour[step].at);
    target?.classList.add('marked');
    target?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  private fail = () => this.failure.set('The server did not answer. Try again.');

  run() {
    this.failure.set('');
    this.http.get<Report>('api/parity', { params: { ...this.fixes } }).subscribe({
      next: r => {
        this.report.set(r);
        // a product that no longer matches goes back to the old path
        const back = this.moved().filter(name => r.products.some(p => p.name === name && p.differing > 0));
        if (back.length) {
          this.moved.update(m => m.filter(name => !back.includes(name)));
          this.moveAnswer.set({ ok: false, text: `Rolled back: ${back.join(', ')} no longer matches.` });
        }
      },
      error: this.fail,
    });
  }

  toggle() {
    this.moveAnswer.set(null);
    if (this.report() || this.moved().length) this.run();
    if (this.single()) this.price();
  }

  move(product: string) {
    this.failure.set('');
    this.http.post<{ moved: boolean; message: string }>('api/move', { product, ...this.fixes }).subscribe({
      next: a => {
        this.moved.update(m => [...m, product]);
        this.moveAnswer.set({ ok: true, text: `HTTP 200. ${a.message}` });
      },
      error: (e: HttpErrorResponse) => e.status === 409 ? this.moveAnswer.set({ ok: false, text: `HTTP 409. ${e.error.message}` }) : this.fail(),
    });
  }

  rollBack(product: string) {
    this.moved.update(m => m.filter(name => name !== product));
    this.moveAnswer.set({ ok: true, text: `${product}: back on the old path.` });
  }

  open() {
    this.failure.set('');
    this.http.get<Replay>('api/replay', { params: { guarded: this.guarded } }).subscribe({ next: r => this.replay.set(r), error: this.fail });
  }

  price() {
    this.fieldErrors.set([]);
    this.http.get<Row>('api/sale', { params: { ...this.one, ...this.fixes } }).subscribe({
      next: r => this.single.set(r),
      error: (e: HttpErrorResponse) => {
        this.single.set(null);
        const errors: Record<string, string[]> = e.error?.errors ?? { server: ['No answer. Try again.'] };
        this.fieldErrors.set(Object.entries(errors).map(([k, v]) => `${k}: ${v[0]}`));
      },
    });
  }

  read() {
    this.http.get<{ legacy: string; next: string; ledger: string }>('api/source').subscribe({ next: s => this.source.set(s), error: this.fail });
  }

  facts(s: Sale) {
    if (s.veteran) return 'veteran';
    if (s.product === 'boat') return `${s.boatFeet} ft`;
    const born = new Date(s.born), sold = new Date(s.soldOn);
    let age = sold.getUTCFullYear() - born.getUTCFullYear();
    if (sold.getUTCMonth() < born.getUTCMonth() || (sold.getUTCMonth() === born.getUTCMonth() && sold.getUTCDate() < born.getUTCDate())) age--;
    const days = Math.round((sold.getTime() - Date.parse(s.residentSince)) / 86400000);
    return `age ${age}, resident ${days} days`;
  }
}
