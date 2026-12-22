import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActionType, ApiService, Change, Impact, Member, PayAction } from './api.service';
import { MoneyPipe } from './ui/money.pipe';
import { PayImpactComponent } from './ui/impact.component';

@Component({
  selector: 'app-new-action',
  imports: [FormsModule, MoneyPipe, PayImpactComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>New pay action</h2>
    <form (ngSubmit)="create()">
      <label>Member
        <select name="member" [(ngModel)]="memberId" (ngModelChange)="refresh()">
          <option value="">Choose a member</option>
          @for (m of members(); track m.id) { <option [value]="m.id">{{ m.name }} ({{ m.unit }})</option> }
        </select>
      </label>
      <label>Action type
        <select name="type" [(ngModel)]="type" (ngModelChange)="refresh()">
          <option value="promotion">Promotion</option>
          <option value="housing">Housing allowance change</option>
          <option value="special">Special duty pay</option>
        </select>
      </label>
      <label>New monthly amount (USD)
        <input name="amount" type="number" min="0" step="0.01" [(ngModel)]="amount" (ngModelChange)="refresh()" />
      </label>
      <label>Effective date
        <input name="effective" type="date" [(ngModel)]="effective" (ngModelChange)="refresh()" />
      </label>
      @if (preview(); as p) {
        <p class="hint">Current amount: {{ p.oldCents | money }}</p>
        <ui-pay-impact [impact]="p" />
      }
      @if (message()) { <p class="warn" role="alert">{{ message() }}</p> }
      <button type="submit" class="primary" [disabled]="!preview()">Create draft</button>
    </form>`,
})
export class NewActionComponent {
  private api = inject(ApiService);
  members = input.required<Member[]>();
  created = output<PayAction>();

  memberId = '';
  type: ActionType = 'housing';
  amount: number | null = null;
  effective = '';
  preview = signal<(Impact & { oldCents: number }) | null>(null);
  message = signal('');
  private latest = 0;

  private change(): Change | null {
    if (!this.memberId || this.amount === null || !this.effective) return null;
    return { memberId: this.memberId, type: this.type, newCents: Math.round(this.amount * 100), effective: this.effective };
  }

  async refresh() {
    const change = this.change();
    const request = ++this.latest;
    this.message.set('');
    if (!change) return this.preview.set(null);
    try {
      const preview = await this.api.preview(change);
      if (request === this.latest) this.preview.set(preview);
    } catch (error) {
      if (request !== this.latest) return;
      this.preview.set(null);
      this.message.set((error as Error).message);
    }
  }

  async create() {
    const change = this.change();
    if (!change) return;
    try {
      this.created.emit(await this.api.create(change));
    } catch (error) {
      this.message.set((error as Error).message);
    }
  }
}
