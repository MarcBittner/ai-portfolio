import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { apr, day, ruleName, tripText } from './format';
import { State } from './state';

@Component({
  selector: 'app-rules',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card" aria-labelledby="rules-h">
      <h2 id="rules-h">Current rules</h2>
      @if (state.rules(); as rules) {
        <p>Version <b id="rule-version">{{ rules.current.version }}</b>, in effect since {{ day(rules.current.effectiveFrom) }}.
          @if (state.config()?.store === 'sqlserver') { The rules are rows in the database, not code. }
          @else { The rules are data, not code; this instance keeps them in memory. }
          Each decision remembers which version it used.</p>
        <div class="scroll" tabindex="0" role="region" aria-label="Rules">
          <table>
            <thead><tr><th>Rule</th><th>Decline if</th><th>Send to a person if</th><th>Approve with a condition if</th><th>Reason given</th></tr></thead>
            <tbody>
              @for (r of rules.current.rules; track r.id) {
                <tr>
                  <td>{{ ruleName(r.name) }}</td>
                  <td>{{ tripText(r, r.declineBound) }}</td>
                  <td>{{ tripText(r, r.referBound) }}</td>
                  <td>
                    {{ tripText(r, r.conditionBound) }}
                    @if (r.condition) { <br><small>{{ r.condition }}</small> }
                  </td>
                  <td>{{ state.reasonText(r.reasonCode) }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>
        <h3>Risk tiers</h3>
        <div class="scroll" tabindex="0" role="region" aria-label="Risk tiers">
          <table>
            <thead><tr><th>Tier</th><th class="n">Credit score from</th><th class="n">APR band</th></tr></thead>
            <tbody>
              @for (t of rules.current.tiers; track t.name) {
                <tr><td>{{ t.name }}</td><td class="n">{{ t.minScore }}</td><td class="n">{{ apr(t.aprMinBps) }} to {{ apr(t.aprMaxBps) }}</td></tr>
              }
            </tbody>
          </table>
        </div>
        <p class="hint">All versions: @for (v of rules.versions; track v.version; let last = $last) { {{ v.version }} (from {{ day(v.effectiveFrom) }}){{ last ? '.' : ',' }} }
          Race, sex, age, religion, marital status and other legally protected traits are not inputs to any rule.</p>
      }
    </section>
  `,
})
export class RulesComponent {
  protected readonly state = inject(State);
  protected readonly apr = apr;
  protected readonly day = day;
  protected readonly ruleName = ruleName;
  protected readonly tripText = tripText;
}
