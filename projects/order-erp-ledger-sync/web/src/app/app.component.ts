import { ChangeDetectionStrategy, Component, DestroyRef, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { JsonPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { EMPTY, Subject, catchError, exhaustMap, filter, startWith, switchMap, timer } from 'rxjs';
import { CartLine, Dashboard, Finding, Order, OrderRequest, WebhookResult } from './models';

const POLL_MS = 1000;
const ACCOUNT_NAMES: Record<string, string> = { '1200': 'Accounts receivable', '4000': 'Sales revenue', '2200': 'Sales tax payable' };
const USD = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

function errorText(e: HttpErrorResponse): string {
  if (e.status === 429) return 'Too many requests: wait a minute and try again.';
  return e.error?.message ?? e.error?.detail ?? e.message;
}

function newIdempotencyKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return 'web-' + Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
}

@Component({
  selector: 'app-root',
  imports: [FormsModule, JsonPipe],
  templateUrl: './app.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AppComponent implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly refreshNow = new Subject<void>();

  readonly data = signal<Dashboard | null>(null);
  readonly status = computed(() => this.data()?.status);
  readonly offline = signal(false);
  readonly hook = signal<WebhookResult | null>(null);
  readonly message = signal('');

  qty: Record<string, number> = {};
  customer = 'acme-outdoor-0042';
  lastRequest: { key: string; body: OrderRequest } | null = null;

  ngOnInit(): void {
    // One request per tick, never two in flight; a user action restarts the timer so its result shows at once.
    this.refreshNow.pipe(
      startWith(undefined),
      switchMap(() => timer(0, POLL_MS).pipe(
        filter(() => !document.hidden),
        exhaustMap(() => this.http.get<Dashboard>('/api/dashboard').pipe(
          catchError(() => { this.offline.set(true); return EMPTY; }),
        )),
      )),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(d => { this.offline.set(false); this.data.set(d); });
  }

  money(cents: number): string {
    return USD.format(cents / 100);
  }

  account(a: string): string {
    return `${a} ${ACCOUNT_NAMES[a] ?? ''}`.trim();
  }

  cart(): CartLine[] {
    return (this.data()?.products ?? []).map(p => ({ sku: p.sku, qty: Number(this.qty[p.sku] ?? 0) })).filter(l => l.qty > 0);
  }

  place(): void {
    this.lastRequest = { key: newIdempotencyKey(), body: { customerRef: this.customer, lines: this.cart() } };
    this.resend();
  }

  resend(): void {
    if (!this.lastRequest) return;
    const { key, body } = this.lastRequest;
    this.http.post<{ order: Order; duplicate: boolean }>('/api/orders', body, { headers: { 'Idempotency-Key': key } }).subscribe({
      next: r => {
        this.message.set(r.duplicate
          ? `Same request replayed: the shop returned the existing order ${r.order.externalRef}. No second order, no second journal.`
          : `Order ${r.order.externalRef} saved. It will post to the ERP in the background.`);
        this.refreshNow.next();
      },
      error: (e: HttpErrorResponse) => this.message.set(errorText(e)),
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

  repair(): void { this.post('/api/reconciliation/repair', {}, 'Repair done: wrong amounts got an adjusting journal; missing ones were queued to post again.'); }

  reset(): void {
    this.qty = {};
    this.lastRequest = null;
    this.hook.set(null);
    this.post('/api/demo/reset', {}, 'Demo data reset.');
  }

  sendWebhook(mode: 'new' | 'replay' | 'bad-signature'): void {
    this.http.post<WebhookResult>('/api/webhooks/shopify/sample?mode=' + mode, {}).subscribe({
      next: r => { this.hook.set(r); this.refreshNow.next(); },
      error: (e: HttpErrorResponse) => this.message.set(errorText(e)),
    });
  }

  findingClass(f: Finding): string {
    return f.kind === 'Lagging' ? 'warn' : 'bad';
  }

  private post(path: string, body: unknown = {}, note = ''): void {
    this.http.post(path, body).subscribe({
      next: () => { if (note) this.message.set(note); this.refreshNow.next(); },
      error: (e: HttpErrorResponse) => this.message.set(errorText(e)),
    });
  }
}
