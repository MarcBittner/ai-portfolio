import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { Impact } from '../api.service';
import { MoneyPipe } from './money.pipe';

@Component({
  selector: 'ui-pay-impact',
  imports: [MoneyPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <dl class="impact">
      <dt>Monthly change</dt><dd>{{ impact().monthlyCents | money: true }}</dd>
      <dt>Back pay ({{ impact().backDays }} days)</dt><dd>{{ impact().backCents | money: true }}</dd>
      <dt>This pay period ({{ impact().currentDays }} of 30 days)</dt><dd>{{ impact().currentCents | money: true }}</dd>
      <dt class="total">Due on this pay run</dt><dd class="total">{{ impact().dueCents | money: true }}</dd>
    </dl>`,
})
export class PayImpactComponent {
  impact = input.required<Impact>();
}
