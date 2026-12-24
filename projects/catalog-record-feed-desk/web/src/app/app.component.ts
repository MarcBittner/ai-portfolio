import { Component, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

interface Status { searchable: number; parked: number; replayed: number; activeRules: string[]; timeline: { at: string; what: string }[]; }
interface Rec { record_id: string; revision: number; title: string; contributor: string; issued: string; format: string; subjects: string; }
interface Group { cause: string; count: number; firstSent: string; recordIds: string[]; sample: string; }
interface Replay { indexed: number; skippedOlder: number; stillParked: { recordId: string; problems: string[] }[]; }
interface Check { name: string; passes: boolean; problems: string[]; }
interface Review { happened: string; now: string; stillOpen: string[]; actions: string[]; }

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './app.component.html',
})
export class AppComponent implements OnInit {
  status = signal<Status | null>(null);
  records = signal<Rec[]>([]);
  groups = signal<Group[]>([]);
  checks = signal<Check[]>([]);
  result = signal<(Replay & { applied: boolean }) | null>(null);
  review = signal<Review | null>(null);
  message = signal('');
  busy = signal(false);
  query = '';
  searched = signal('');
  dateRule = false;
  subjectRule = false;

  ngOnInit() {
    this.run(() => this.refresh());
  }

  search() {
    this.run(() => this.find());
  }

  replay(apply: boolean) {
    const rules = [
      ...(this.dateRule ? ['date-from-dateIssued'] : []),
      ...(this.subjectRule ? ['subject-from-term'] : []),
    ];
    this.run(async () => {
      const out = await this.call<Replay>(apply ? 'replay' : 'replay/preview', { rules });
      this.result.set({ ...out, applied: apply });
      await this.refresh();
    });
  }

  saveCheck(recordId: string) {
    this.run(async () => {
      this.checks.set(await this.call<Check[]>(`contract-checks/${recordId}`, {}));
      await this.refresh();
      this.message.set(`Saved the message for ${recordId} as a contract check.`);
    });
  }

  writeReview() {
    this.run(async () => this.review.set(await this.call<Review>('incident-review')));
  }

  reset() {
    this.run(async () => {
      await this.call('reset', {});
      this.result.set(null);
      this.review.set(null);
      this.query = '';
      this.dateRule = this.subjectRule = false;
      await this.refresh();
    });
  }

  pretty(payload: string) {
    return JSON.stringify(JSON.parse(payload), null, 2);
  }

  private async find() {
    this.records.set(await this.call<Rec[]>(`records?q=${encodeURIComponent(this.query)}`));
    this.searched.set(this.query.trim());
  }

  private async refresh() {
    this.status.set(await this.call<Status>('status'));
    this.groups.set(await this.call<Group[]>('parked'));
    this.checks.set(await this.call<Check[]>('contract-checks'));
    await this.find();
    if (this.review()) this.review.set(await this.call<Review>('incident-review'));
  }

  private async run(work: () => Promise<unknown>) {
    this.busy.set(true);
    this.message.set('');
    try {
      await work();
    } catch (error) {
      this.message.set((error as Error).message);
    } finally {
      this.busy.set(false);
    }
  }

  private async call<T>(path: string, body?: unknown): Promise<T> {
    const response = await fetch(`api/v1/${path}`, body === undefined ? undefined : {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => null);
    if (!response.ok || data === null) throw new Error(data?.error ?? 'The service did not answer. Try again in a moment.');
    return data as T;
  }
}
