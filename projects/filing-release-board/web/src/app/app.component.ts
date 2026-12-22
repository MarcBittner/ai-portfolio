import { Component, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Row, View } from './models';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [DatePipe],
  templateUrl: './app.component.html',
})
export class AppComponent {
  private http = inject(HttpClient);

  team = signal('filings');
  role = signal('manager');
  view = signal<View | null>(null);
  isManager = computed(() => this.role() === 'manager');
  message = signal('');

  committed = computed(() => this.rows().filter(r => r.plan.committed));
  deferred = computed(() => this.rows().filter(r => !r.plan.committed));
  qaPlanned = computed(() => this.committed().reduce((n, r) => n + r.item.qaDays, 0));
  mix = computed(() => {
    const days = new Map<string, number>();
    for (const r of this.committed()) days.set(r.item.kind, (days.get(r.item.kind) ?? 0) + r.item.devDays);
    return [...days].map(([kind, n]) => `${kind} ${n}`).join(' · ');
  });

  private rows = computed<Row[]>(() => {
    const v = this.view();
    if (!v) return [];
    return v.board.items.map(item => {
      const plan = v.plan.find(p => p.itemId === item.id)!;
      return {
        item,
        plan,
        developer: v.board.developers.find(d => d.id === plan.developerId)?.name ?? '',
        stage: item.tested ? 'Done' : item.reviewed ? 'In QA' : 'Needs review',
        defects: v.board.defects.filter(d => d.itemId === item.id && d.open),
      };
    });
  });

  constructor() {
    this.load();
  }

  name(developerId: string) {
    return this.view()!.board.developers.find(d => d.id === developerId)?.name ?? developerId;
  }

  pickTeam(team: string) {
    this.team.set(team);
    this.load();
  }

  load() {
    this.message.set('');
    this.send('GET', 'board');
  }

  send(method: string, path: string, body?: unknown) {
    const headers = new HttpHeaders({ 'X-Role': this.role() });
    this.http.request<View>(method, `api/teams/${this.team()}/${path}`, { headers, body }).subscribe({
      next: v => {
        this.view.set(v);
        this.message.set('');
      },
      error: (e: HttpErrorResponse) => {
        this.message.set(e.error?.error ?? 'The server did not answer. Try again.');
      },
    });
  }

  num(event: Event) {
    return Number((event.target as HTMLInputElement).value);
  }

  text(event: Event) {
    return (event.target as HTMLInputElement).value;
  }
}
