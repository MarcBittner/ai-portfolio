import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, errorText } from './api';
import { KIND_LABEL, OUTCOME_LABEL, STATUS_LABEL, apr, metricValue, money, ruleName, sourceLabel, when } from './format';
import { ReplayResponse, RuleInputs, RuleOutcome } from './models';
import { State } from './state';

@Component({
  selector: 'app-trace',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card" aria-labelledby="trace-h" id="trace">
      <h2 id="trace-h">Decision trace</h2>
      @if (state.applications().length) {
        <label>Application
          <select [ngModel]="state.selectedId()" (ngModelChange)="state.select($event)">
            @for (a of state.applications(); track a.id) {
              <option [ngValue]="a.id">#{{ a.id }} {{ a.applicantName }}, {{ money(a.loanAmountCents) }}: {{ a.finalOutcome ? outcomeLabel[a.finalOutcome] : 'Under review' }}</option>
            }
          </select>
        </label>
      }
      @if (state.selected(); as a) {
        @let d = a.decision;
        @let r = d.result;
        <p class="verdict" id="final">
          Application #{{ a.id }}:
          @if (a.finalOutcome; as o) { <span class="badge {{ o }}">{{ outcomeLabel[o] }}</span> }
          @else { <span class="badge Refer">Under review</span> }
        </p>
        <ol class="stages">
          <li>
            <h3>Intake</h3>
            <p>{{ a.applicantName }}, SSN ending {{ a.ssnLast4 }} (the full number is not kept). Received {{ when(a.submittedAt) }}.</p>
            <p>Asks for {{ money(a.loan.loanAmountCents) }} over {{ a.loan.termMonths }} months, secured by {{ money(a.loan.collateralValueCents) }},
              stating {{ money(a.loan.statedMonthlyIncomeCents) }} a month.</p>
          </li>
          <li>
            <h3>Data pulls</h3>
            <div class="scroll" tabindex="0" role="region" aria-label="Data pull results">
              <table>
                <thead><tr><th>Source</th><th>Result</th><th class="n">Attempts</th><th class="n">Time</th><th>Note</th></tr></thead>
                <tbody>
                  @for (p of d.pulls; track p.source) {
                    <tr>
                      <td>{{ sourceLabel(p.source) }}</td>
                      <td><span class="badge" [class.Pass]="p.status === 'Ok'" [class.Fail]="p.status !== 'Ok'">{{ p.status }}</span></td>
                      <td class="n">{{ p.attempts }}</td><td class="n">{{ p.durationMs }} ms</td><td>{{ p.detail }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
            <dl class="facts">
              @for (f of facts(); track f[0]) { <div><dt>{{ f[0] }}</dt><dd>{{ f[1] }}</dd></div> }
            </dl>
          </li>
          <li>
            <h3>Rules <small>(rule set version {{ d.ruleSetVersion }})</small></h3>
            <div class="scroll" tabindex="0" role="region" aria-label="Rule results">
              <table id="rule-results">
                <thead><tr><th>Rule</th><th class="n">Observed</th><th class="n">Limit</th><th>Result</th><th>Reason</th></tr></thead>
                <tbody>
                  @for (o of r.rules; track o.ruleId) {
                    <tr>
                      <td>{{ ruleName(o.name) }}</td>
                      <td class="n">{{ value(o, o.observed) }}</td>
                      <td class="n">{{ o.limit === null ? '—' : limit(o) }}</td>
                      <td><span class="badge {{ o.verdict }}">{{ o.verdict }}</span></td>
                      <td>{{ o.reasonCode ? state.reasonText(o.reasonCode) : '' }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          </li>
          <li>
            <h3>Decision</h3>
            <p><span class="badge {{ r.outcome }}" id="outcome">{{ outcomeLabel[r.outcome] }}</span> by the system, {{ when(d.decidedAt) }}</p>
            <dl class="facts">
              <div><dt>Risk tier</dt><dd>{{ r.riskTier ?? 'none' }}</dd></div>
              @if (r.aprMinBps !== null && r.aprMaxBps !== null) { <div><dt>APR band</dt><dd>{{ apr(r.aprMinBps) }} to {{ apr(r.aprMaxBps) }}</dd></div> }
              <div><dt>Estimated monthly payment</dt><dd>{{ money(r.monthlyPaymentCents) }}</dd></div>
            </dl>
            @if (r.conditions.length) {
              <p>Conditions:</p>
              <ul>@for (c of r.conditions; track c) { <li>{{ c }}</li> }</ul>
            }
            @if (r.adverseActionReasons.length) {
              <p>Reasons the applicant is given (adverse action notice, at most four):</p>
              <ol id="adverse">@for (c of r.adverseActionReasons; track c) { <li>{{ state.reasonText(c) }}</li> }</ol>
            }
            @if (r.unavailableSources.length) {
              <p>Missing data is never guessed. Not available: {{ unavailable() }}.</p>
            }
            <button type="button" class="secondary" id="replay" (click)="replay(a.id)">Replay this decision</button>
            <div role="status">
              @if (replayed(); as p) {
                <p class="notice" id="replay-result" [class.bad]="!p.matches">
                  @if (p.matches) {
                    Match. Re-running rule set version {{ p.ruleSetVersion }} on the stored inputs gives the same answer: {{ outcomeLabel[p.replayed.outcome] }}.
                  } @else {
                    Mismatch: recorded {{ outcomeLabel[p.recorded.outcome] }}, replay gives {{ outcomeLabel[p.replayed.outcome] }}.
                  }
                </p>
              }
            </div>
          </li>
          <li>
            <h3>Routing</h3>
            @if (a.review; as c) {
              <p>Sent to the review queue as case #{{ c.id }}: {{ kindLabel[c.kind] }}. Status: <b>{{ statusLabel[c.status] }}</b>.
                @if (c.resolvedBy) { Decided by {{ c.resolvedBy }}. } @else { Due {{ when(c.slaDueAt) }}. <a href="#queue">Go to the queue</a> }
              </p>
              @if (c.reasonCodes.length) {
                <p>Reviewer's decline reasons:</p>
                <ul>@for (code of c.reasonCodes; track code) { <li>{{ state.reasonText(code) }}</li> }</ul>
              }
            } @else {
              <p>No exception, so nobody needs to look at it.</p>
              @if (r.outcome === 'Decline') {
                <form (ngSubmit)="override(a.id)" class="stack">
                  <label>Why should this decline be overturned? (10 to 500 characters)
                    <textarea name="why" [ngModel]="reason()" (ngModelChange)="reason.set($event)" maxlength="500" rows="2"></textarea>
                  </label>
                  <div><button type="submit" id="override" [disabled]="overriding() || reason().trim().length < 10">Request override as {{ state.reviewer() }}</button></div>
                  <p class="hint">A second reviewer has to approve it before anything changes.</p>
                </form>
              }
            }
          </li>
        </ol>
      } @else {
        <p>Submit an application above to see each step of its decision.</p>
      }
      <div role="alert">@if (error()) { <p class="notice bad">{{ error() }}</p> }</div>
    </section>
  `,
})
export class TraceComponent {
  protected readonly state = inject(State);
  private readonly api = inject(Api);

  protected readonly outcomeLabel = OUTCOME_LABEL;
  protected readonly kindLabel = KIND_LABEL;
  protected readonly statusLabel = STATUS_LABEL;
  protected readonly money = money;
  protected readonly apr = apr;
  protected readonly when = when;
  protected readonly ruleName = ruleName;
  protected readonly sourceLabel = sourceLabel;

  private readonly replayOf = signal<{ id: number; generation: number; result: ReplayResponse } | null>(null);
  protected readonly replayed = computed(() => {
    const p = this.replayOf();
    return p && p.id === this.state.selectedId() && p.generation === this.state.generation() ? p.result : null;
  });
  protected readonly reason = signal('');
  protected readonly overriding = signal(false);
  private readonly failure = signal<{ id: number; text: string } | null>(null);
  protected readonly error = computed(() => this.failure()?.id === this.state.selectedId() ? this.failure()!.text : '');

  constructor() {
    effect(() => {
      this.state.selectedId();
      untracked(() => this.reason.set(''));
    });
  }

  protected readonly facts = computed(() => {
    const i: RuleInputs | undefined = this.state.selected()?.decision.inputs;
    if (!i) return [];
    const show = <T>(v: T | null, text: (v: T) => string = String) => v === null ? 'not available' : text(v);
    return [
      ['Credit score', i.creditScore === null && i.tradelineCount !== null ? 'no score' : show(i.creditScore)],
      ['Credit accounts', show(i.tradelineCount)],
      ['Derogatory marks', show(i.derogatoryCount)],
      ['Bankruptcies', show(i.bankruptcyCount)],
      ['Monthly debt', show(i.monthlyDebtCents, money)],
      ['Verified monthly income', show(i.verifiedMonthlyIncomeCents, money)],
      ['Months employed', show(i.employmentMonths)],
      ['Identity', show(i.identity)],
      ['Fraud alerts', show(i.fraudAlertCount)],
    ];
  });

  protected unavailable(): string {
    return (this.state.selected()?.decision.result.unavailableSources ?? []).map(sourceLabel).join(', ');
  }

  protected value(o: RuleOutcome, v: number | null): string {
    return metricValue(this.state.rule(o.ruleId)?.metric, v);
  }

  protected limit(o: RuleOutcome): string {
    const direction = this.state.rule(o.ruleId)?.direction;
    const word = direction === 'AtLeast' ? 'at least ' : direction === 'AtMost' ? 'at most ' : '';
    return word + this.value(o, o.limit);
  }

  protected replay(id: number): void {
    this.failure.set(null);
    const generation = this.state.generation();
    this.api.replay(id).subscribe({
      next: result => this.replayOf.set({ id, generation, result }),
      error: (e: HttpErrorResponse) => this.failure.set({ id, text: errorText(e) }),
    });
  }

  protected override(id: number): void {
    if (this.overriding()) return;
    this.overriding.set(true);
    this.failure.set(null);
    this.api.override(id, this.state.reviewer(), this.reason().trim()).subscribe({
      next: () => { this.overriding.set(false); this.reason.set(''); this.state.refresh(); },
      error: (e: HttpErrorResponse) => { this.overriding.set(false); this.failure.set({ id, text: errorText(e) }); },
    });
  }
}
