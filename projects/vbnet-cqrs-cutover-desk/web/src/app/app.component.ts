import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DecimalPipe } from '@angular/common';

interface Price { net: number; tax: number; shipping: number; total: number; }
interface Row { id: number; order: { quantity: number; unitPrice: number; weightKg: number; customerCode: string }; legacy: Price; ported: Price; rules: string[]; }
interface Report { orders: number; differing: number; delta: number; byRule: Record<string, number>; rows: Row[]; }
interface Session { token: string; name: string; scope: string; }
type Rule = 'rounding' | 'codes' | 'weight';

@Component({
  selector: 'app-root',
  imports: [FormsModule, DecimalPipe],
  templateUrl: './app.component.html',
})
export class AppComponent {
  private http = inject(HttpClient);
  readonly rules: { key: Rule; title: string; why: string }[] = [
    { key: 'rounding', title: 'Money rounding', why: "VB's Math.Round sends a half cent to the even cent. The first port rounds it up." },
    { key: 'codes', title: 'Customer code match', why: 'The VB file says Option Compare Text, so "gov-507" is tax exempt. The first port matches capitals only.' },
    { key: 'weight', title: 'Shipping weight', why: "VB's CInt(5.6) is 6. The first port's (int) cast gives 5 and charges the lighter band." },
  ];
  readonly fixes: Record<Rule, boolean> = { rounding: false, codes: false, weight: false };
  readonly report = signal<Report | null>(null);
  readonly shown = signal(8);
  readonly failure = signal('');

  order = { quantity: '12', unitPrice: '4.20', weightKg: '5.6', customerCode: 'gov-507' };
  readonly single = signal<Row | null>(null);
  readonly fieldErrors = signal<string[]>([]);

  readonly session = signal<Session | null>(null);
  readonly stages = ['UAT', 'Pre-production', 'Production'];
  stage = 'Production';
  readonly answer = signal<{ status: number; text: string } | null>(null);
  readonly source = signal<{ legacy: string; ported: string } | null>(null);

  readonly tour = [
    { at: 'parity', text: 'An old VB.NET order service was rewritten as a C# query handler. 120 made-up recorded orders run through both. Start with the blue button in step 1.' },
    { at: 'fixes', text: 'Each difference comes from one porting mistake. Tick the three fixes and watch the count fall to zero.' },
    { at: 'single', text: 'Try one order of your own. The legacy and the ported answer stand side by side.' },
    { at: 'release', text: 'Releasing is a command behind a JWT. Sign in as the developer and approve: the API answers 403. Then sign in as the release manager.' },
    { at: 'code', text: 'Both pieces of code that just ran can be read here.' },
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

  run() {
    this.failure.set('');
    this.http.get<Report>('api/parity', { params: { ...this.fixes } }).subscribe({
      next: r => this.report.set(r),
      error: () => this.failure.set('The server did not answer. Try again.'),
    });
  }

  toggle() {
    this.answer.set(null);
    if (this.report()) this.run();
    if (this.single()) this.price();
  }

  price() {
    this.fieldErrors.set([]);
    this.http.get<Row>('api/price', { params: { ...this.order, ...this.fixes } }).subscribe({
      next: r => this.single.set(r),
      error: (e: HttpErrorResponse) => {
        this.single.set(null);
        const errors: Record<string, string[]> = e.error?.errors ?? { server: ['No answer. Try again.'] };
        this.fieldErrors.set(Object.entries(errors).map(([k, v]) => `${k}: ${v[0]}`));
      },
    });
  }

  signIn(role: string) {
    this.answer.set(null);
    this.http.post<Session>('api/token', { role }).subscribe({
      next: s => this.session.set(s),
      error: () => this.answer.set({ status: 0, text: 'Sign-in failed. Try again.' }),
    });
  }

  claims(token: string): string {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.stringify(JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, '='))), null, 1);
  }

  approve(tamper = false) {
    let token = this.session()?.token;
    if (token && tamper) {
      const parts = token.split('.');
      parts[2] = (parts[2][0] === 'A' ? 'B' : 'A') + parts[2].slice(1);
      token = parts.join('.');
    }
    const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
    this.http.post<{ message: string }>('api/release', { stage: this.stage, ...this.fixes }, { headers }).subscribe({
      next: r => this.answer.set({ status: 200, text: r.message }),
      error: (e: HttpErrorResponse) => this.answer.set({
        status: e.status,
        text: e.status === 401 ? 'Refused: no valid token. Sign in first; a changed token fails its signature check.'
          : e.status === 403 ? 'Refused: this token has no release.approve scope.'
          : e.error?.message ?? 'The server did not answer. Try again.',
      }),
    });
  }

  read() {
    this.http.get<{ legacy: string; ported: string }>('api/source').subscribe({
      next: s => this.source.set(s),
      error: () => this.failure.set('The server did not answer. Try again.'),
    });
  }
}
