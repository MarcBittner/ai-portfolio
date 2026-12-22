import { ChangeDetectionStrategy, Component, input } from '@angular/core';

@Component({
  selector: 'ui-stat-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<div class="stat"><span class="value">{{ value() }}</span><span class="label">{{ label() }}</span></div>`,
})
export class StatCardComponent {
  label = input.required<string>();
  value = input.required<string | number>();
}
