import { Component, OnDestroy, OnInit, signal } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { Finding, JournalEntry, Order, Product, Reconciliation, Status } from './models';

const ACCOUNT_NAMES: Record<string, string> = { '1200': 'Accounts receivable', '4000': 'Sales revenue', '2200': 'Sales tax payable' };

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './app.component.html',
})
export class AppComponent implements OnInit, OnDestroy {
  products = signal<Product[]>([]);
  orders = signal<Order[]>([]);
  ledger = signal<JournalEntry[]>([]);
  rec = signal<Reconciliation | null>(null);
  status = signal<Status | null>(null);
  message = signal('');
  qty: Record<string, number> = {};
  customer = 'acme-outdoor-0042';
  lastKey = '';
  lastBody: { customerRef: string; lines: { sku: string; qty: number }[] } | null = null;
  private timer: ReturnType<typeof setInterval> | undefined;

  constructor(private http: HttpClient) {}

  ngOnInit(): void {
    this.refresh();
    this.timer = setInterval(() => this.refresh(), 1000);
  }

  ngOnDestroy(): void {
    if (this.timer) clearInterval(this.timer);
  }

  refresh(): void {
    this.http.get<Product[]>('/api/products').subscribe(v => this.products.set(v));
    this.http.get<Order[]>('/api/orders').subscribe(v => this.orders.set(v));
    this.http.get<JournalEntry[]>('/api/ledger').subscribe(v => this.ledger.set(v));
    this.http.get<Reconciliation>('/api/reconciliation').subscribe(v => this.rec.set(v));
    this.http.get<Status>('/api/status').subscribe(v => this.status.set(v));
  }

  money(cents: number): string {
    return (cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' });
  }

  account(a: string): string {
    return `${a} ${ACCOUNT_NAMES[a] ?? ''}`.trim();
  }

  cart(): { sku: string; qty: number }[] {
    return this.products().map(p => ({ sku: p.sku, qty: Number(this.qty[p.sku] ?? 0) })).filter(l => l.qty > 0);
  }

  place(): void {
    const lines = this.cart();
    this.lastKey = 'web-' + Math.random().toString(36).slice(2, 10);
    this.lastBody = { customerRef: this.customer, lines };
    this.send();
  }

  resend(): void {
    if (this.lastBody) this.send();
  }

  private send(): void {
    this.http.post<{ order: Order; duplicate: boolean }>('/api/orders', this.lastBody, { headers: { 'Idempotency-Key': this.lastKey } }).subscribe({
      next: r => {
        this.message.set(r.duplicate
          ? `Same request replayed: the shop returned the existing order ${r.order.externalRef}. No second order, no second journal.`
          : `Order ${r.order.externalRef} saved. It will post to the ERP in the background.`);
        this.refresh();
      },
      error: (e: HttpErrorResponse) => this.message.set(e.error?.message ?? e.error?.detail ?? e.message),
    });
  }

  post(path: string, body: unknown = {}, note = ''): void {
    this.http.post(path, body).subscribe({
      next: () => { if (note) this.message.set(note); this.refresh(); },
      error: (e: HttpErrorResponse) => this.message.set(e.error?.message ?? e.message),
    });
  }

  outage(on: boolean): void {
    this.post('/api/erp/outage', { on }, on ? 'ERP is down: orders keep saving and wait in the outbox.' : 'ERP is back: the worker retries with backoff.');
  }

  failNext(): void { this.post('/api/erp/fail-next', { count: 2 }, 'The next 2 ERP posts will fail with a 503.'); }
  loseReply(): void { this.post('/api/erp/lose-reply', { count: 1 }, 'The next post will be written by the ERP but the reply is lost.'); }
  drift(kind: 'tamper' | 'delete'): void {
    this.post('/api/erp/drift', { kind }, kind === 'delete' ? 'Deleted the newest journal inside the ERP.' : 'Changed the newest journal amount inside the ERP by $5.00.');
  }
  runSync(): void { this.post('/api/sync/run'); }
  repair(): void { this.post('/api/reconciliation/repair', {}, 'Repair re-queued the affected orders; the worker re-posts them.'); }
  reset(): void { this.qty = {}; this.lastBody = null; this.post('/api/demo/reset', {}, 'Demo data reset.'); }

  findingClass(f: Finding): string {
    return f.kind === 'Lagging' ? 'warn' : 'bad';
  }
}
