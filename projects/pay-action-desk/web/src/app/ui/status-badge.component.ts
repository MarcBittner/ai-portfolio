import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { Status } from '../api.service';

const LABELS: Record<Status, string> = {
  draft: 'Draft', returned: 'Returned', submitted: 'Waiting on approval', approved: 'Approved', posted: 'Posted to pay',
};

@Component({
  selector: 'ui-status-badge',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span class="badge" [class]="status()">{{ label() }}</span>`,
})
export class StatusBadgeComponent {
  status = input.required<Status>();
  label = computed(() => LABELS[this.status()]);
}
