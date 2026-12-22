import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { PayAction } from '../api.service';
import { MoneyPipe } from './money.pipe';
import { StatusBadgeComponent } from './status-badge.component';

@Component({
  selector: 'ui-action-table',
  imports: [MoneyPipe, StatusBadgeComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="scroll">
      <table>
        <thead><tr><th>Action</th><th>Member</th><th>Change</th><th>Effective</th><th class="num">Due this run</th><th>Status</th></tr></thead>
        <tbody>
          @for (a of actions(); track a.id) {
            <tr [class.selected]="a.id === selected()">
              <td><button type="button" class="link" (click)="open.emit(a.id)">{{ a.id }}</button></td>
              <td>{{ a.member.name }}<small>{{ a.member.unit }}</small></td>
              <td>{{ a.typeLabel }}@if (!a.document) {<small class="warn">Document missing</small>}</td>
              <td>{{ a.effective }}</td>
              <td class="num">{{ a.impact.dueCents | money: true }}</td>
              <td><ui-status-badge [status]="a.status" /></td>
            </tr>
          } @empty {
            <tr><td colspan="6">No pay actions in this view.</td></tr>
          }
        </tbody>
      </table>
    </div>`,
})
export class ActionTableComponent {
  actions = input.required<PayAction[]>();
  selected = input<string>();
  open = output<string>();
}
