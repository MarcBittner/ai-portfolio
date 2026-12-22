import { ChangeDetectionStrategy, Component, OnInit, computed, inject, signal } from '@angular/core';
import { JsonPipe } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { Answer, Console, Order } from './models';

@Component({
  selector: 'app-root',
  imports: [FormsModule, JsonPipe],
  templateUrl: './app.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AppComponent implements OnInit {
  private readonly http = inject(HttpClient);

  readonly data = signal<Console | null>(null);
  readonly selectedId = signal('');
  readonly answer = signal<Answer | null>(null);
  readonly busy = signal(false);
  readonly error = signal('');

  readonly orders = computed(() => [...(this.data()?.orders ?? [])].reverse());
  readonly selected = computed(() => this.data()?.orders.find(o => o.id === this.selectedId()) ?? null);
  readonly dead = computed(() => this.orders().flatMap(o =>
    o.deliveries.filter(d => d.status === 'dead-letter').map(d => ({ order: o, delivery: d }))));

  scenario = 'PAYMENT_TIMEOUT';
  question = 'Why did this order stop?';

  ngOnInit(): void {
    this.load();
  }

  load(select?: string): void {
    this.http.get<Console>('/api/console').subscribe({
      next: data => {
        this.data.set(data);
        const stuck = [...data.orders].reverse().find(o => o.deliveries.some(d => d.status === 'dead-letter'));
        this.select(select ?? stuck?.id ?? data.orders.at(-1)?.id ?? '');
      },
      error: e => this.fail(e),
    });
  }

  select(id: string): void {
    this.selectedId.set(id);
    this.answer.set(null);
  }

  publish(): void {
    this.post<Order>('/api/orders', { scenario: this.scenario }, o => this.load(o.id));
  }

  redrive(order: Order): void {
    this.post<Order>(`/api/orders/${order.id}/redrive`, {}, o => this.load(o.id));
  }

  reset(): void {
    this.post('/api/reset', {}, () => this.load());
  }

  ask(order: Order): void {
    this.busy.set(true);
    this.post<Answer>(`/api/orders/${order.id}/ask`, { question: this.question }, a => {
      if (order.id === this.selectedId()) this.answer.set(a);
    });
  }

  private post<T>(url: string, body: unknown, next: (value: T) => void): void {
    this.error.set('');
    this.http.post<T>(url, body).subscribe({
      next: v => { this.busy.set(false); next(v); },
      error: e => this.fail(e),
    });
  }

  private fail(e: HttpErrorResponse): void {
    this.busy.set(false);
    this.error.set(e.error?.message ?? e.message);
  }

  delivery(order: Order, queue: string) {
    return order.deliveries.find(d => d.queue === queue);
  }

  fixLabel(order: Order): string {
    return this.data()?.scenarios.find(s => s.id === order.scenario)?.fix ?? '';
  }

  label(order: Order): string {
    return this.data()?.scenarios.find(s => s.id === order.scenario)?.label ?? order.scenario;
  }

  stateStatus(order: Order, state: string): string {
    const steps = order.steps.filter(s => s.state === state);
    return steps.length ? steps[steps.length - 1].status : 'not-run';
  }

  retries(order: Order, state: string): number {
    return order.steps.filter(s => s.state === state && s.status === 'retrying').length;
  }
}
