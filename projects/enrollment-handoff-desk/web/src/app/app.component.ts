import { Component, OnInit, inject, signal } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';

interface Student { id: string; name: string; program: string; done: number; cause: string | null; attempts: number }
interface Cause { code: string; title: string; why: string; fix: string | null; error: string; step: string; fixApplied: boolean; blocked: number }
interface Option { code: string; title: string; effort: string; prevents: string; risk: string }
interface Board {
  term: string; daysToStart: number; admitted: number; ready: number; blocked: number; steps: string[];
  students: Student[]; causes: Cause[]; options: Option[]; decision: { option: string; reason: string } | null;
}
interface Draft { text: string; source: string; note: string }

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  templateUrl: './app.component.html',
})
export class AppComponent implements OnInit {
  private http = inject(HttpClient);
  private visitor = Math.random().toString(36).slice(2, 12);

  board = signal<Board | null>(null);
  selected = signal<Student | null>(null);
  log = signal<string[]>([]);
  draft = signal<Draft | null>(null);
  review = signal('');
  message = signal('');
  busy = signal(false);
  showAll = signal(false);
  option = 'gate';
  reason = '';

  ngOnInit() { this.load(); }

  students(): Student[] {
    const all = this.board()?.students ?? [];
    return this.showAll() ? all : all.filter(s => s.cause || s.id === this.selected()?.id);
  }

  causeTitle(code: string | null): string {
    return this.board()?.causes.find(c => c.code === code)?.title ?? '';
  }

  load() {
    this.http.get<Board>('/api/board').subscribe({
      next: b => {
        this.board.set(b);
        const s = this.selected();
        if (s) this.open(b.students.find(x => x.id === s.id) ?? s);
      },
      error: e => this.fail(e),
    });
  }

  open(s: Student) {
    this.selected.set(s);
    this.http.get<{ log: string[] }>(`/api/students/${s.id}`).subscribe({ next: r => this.log.set(r.log), error: e => this.fail(e) });
  }

  fix(c: Cause) { this.post(`/api/causes/${c.code}/fix`, () => this.message.set(`Done: ${c.fix}. Now replay the students.`)); }

  replayCause(c: Cause) { this.post<{ message: string }>(`/api/causes/${c.code}/replay`, r => this.message.set(r.message)); }

  replayStudent(s: Student) { this.post<{ message: string }>(`/api/students/${s.id}/replay`, r => this.message.set(`${s.name}: ${r.message}`)); }

  writeDraft() { this.post<Draft>('/api/draft', d => this.draft.set(d)); }

  writeReview() {
    this.http.get<{ text: string }>('/api/review').subscribe({ next: r => this.review.set(r.text), error: e => this.fail(e) });
  }

  record() {
    this.post('/api/decision', () => { this.message.set('Decision recorded.'); this.writeReview(); }, { option: this.option, reason: this.reason });
  }

  reset() {
    this.post('/api/reset', () => {
      this.selected.set(null); this.draft.set(null); this.review.set(''); this.reason = ''; this.message.set('Sample data restored.');
    });
  }

  private post<T>(url: string, then: (r: T) => void, body: unknown = null) {
    this.busy.set(true);
    this.http.post<T>(url, body, { headers: { 'x-visitor-id': this.visitor } }).subscribe({
      next: r => { this.busy.set(false); then(r); this.load(); },
      error: e => this.fail(e),
    });
  }

  private fail(e: HttpErrorResponse) {
    this.busy.set(false);
    this.message.set(e.error?.detail ?? 'The request failed. Try again.');
  }
}
