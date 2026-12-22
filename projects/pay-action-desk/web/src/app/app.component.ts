import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService, HistoryEntry, Member, PayAction, Queue, Role, Status } from './api.service';
import { NewActionComponent } from './new-action.component';
import { ActionTableComponent } from './ui/action-table.component';
import { PayImpactComponent } from './ui/impact.component';
import { MoneyPipe } from './ui/money.pipe';
import { StatCardComponent } from './ui/stat-card.component';
import { StatusBadgeComponent } from './ui/status-badge.component';

type Filter = 'all' | Status;

@Component({
  selector: 'app-root',
  imports: [DatePipe, FormsModule, NewActionComponent, ActionTableComponent, PayImpactComponent, MoneyPipe, StatCardComponent, StatusBadgeComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './app.component.html',
})
export class AppComponent {
  private api = inject(ApiService);

  readonly roles: { id: Role; label: string }[] = [
    { id: 'clerk', label: 'Clerk' }, { id: 'approver', label: 'Approver' }, { id: 'payroll', label: 'Payroll' },
  ];
  readonly filters: { id: Filter; label: string }[] = [
    { id: 'all', label: 'All' }, { id: 'draft', label: 'Draft' }, { id: 'returned', label: 'Returned' },
    { id: 'submitted', label: 'Waiting on approval' }, { id: 'approved', label: 'Approved' }, { id: 'posted', label: 'Posted' },
  ];

  role = signal<Role>('clerk');
  user = signal('');
  queue = signal<Queue | null>(null);
  members = signal<Member[]>([]);
  filter = signal<Filter>('all');
  selectedId = signal<string | undefined>(undefined);
  history = signal<HistoryEntry[]>([]);
  creating = signal(false);
  notice = signal('');
  error = signal('');
  reason = '';

  actions = computed(() => this.queue()?.actions ?? []);
  visible = computed(() => this.actions().filter((a) => this.filter() === 'all' || a.status === this.filter()));
  selected = computed(() => this.actions().find((a) => a.id === this.selectedId()));
  waiting = computed(() => this.actions().filter((a) => a.status === 'submitted').length);
  missing = computed(() => this.actions().filter((a) => !a.document).length);
  backPay = computed(() => this.actions().filter((a) => a.status !== 'posted').reduce((sum, a) => sum + a.impact.backCents, 0));
  approved = computed(() => this.actions().filter((a) => a.status === 'approved').length);

  constructor() { void this.useRole('clerk'); }

  async useRole(role: Role) {
    await this.run(async () => {
      const session = await this.api.signIn(role);
      this.role.set(session.role);
      this.user.set(session.name);
      await this.load();
    });
  }

  async open(id: string) {
    this.creating.set(false);
    this.selectedId.set(id);
    this.history.set([]);
    this.reason = '';
    this.notice.set('');
    await this.run(async () => this.history.set(await this.api.history(id)));
  }

  async act(action: PayAction, verb: 'document' | 'submit' | 'approve' | 'return') {
    await this.run(async () => {
      await this.api.act(action, verb, this.reason);
      this.reason = '';
      this.history.set(await this.api.history(action.id));
      await this.load();
    });
  }

  async runPay() {
    await this.run(async () => {
      const result = await this.api.payRun();
      const total = new MoneyPipe().transform(result.totalCents, true);
      this.notice.set(result.repeated
        ? `This period was already run: ${result.count} action(s), ${total}. Nothing was paid twice.`
        : `Pay run posted ${result.count} action(s), ${total}.`);
      await this.load();
      const id = this.selectedId();
      if (id) this.history.set(await this.api.history(id));
    });
  }

  async reset() {
    await this.run(async () => {
      await this.api.reset();
      this.selectedId.set(undefined);
      this.creating.set(false);
      this.filter.set('all');
      await this.load();
      this.notice.set('Sample data restored.');
    });
  }

  async created(action: PayAction) {
    await this.run(() => this.load());
    this.filter.set('all');
    await this.open(action.id);
    this.notice.set(`${action.id} saved as a draft.`);
  }

  async startCreate() {
    await this.run(async () => this.members.set(await this.api.members()));
    this.selectedId.set(undefined);
    this.creating.set(true);
  }

  private async load() {
    this.queue.set(await this.api.queue());
  }

  private async run(work: () => Promise<unknown>) {
    this.error.set('');
    this.notice.set('');
    try {
      await work();
    } catch (error) {
      const message = (error as Error).message;
      await this.load().catch(() => undefined);
      this.error.set(message);
    }
  }
}
