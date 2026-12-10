import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, errorText, newKey } from './api';
import { OUTCOME_LABEL, centsToInput, money, parseDollars } from './format';
import { Preset, SubmitRequest } from './models';
import { State } from './state';

const EXPECTED: Record<string, string> = {
  clean: 'approved automatically',
  'thin-file': 'referred: too little credit history',
  'high-dti': 'declined: too much debt for the income',
  'bureau-outage': 'referred: credit bureau does not answer',
  'identity-mismatch': 'referred: identity does not match',
};

@Component({
  selector: 'app-submit',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card" aria-labelledby="submit-h">
      <h2 id="submit-h">Submit a loan application</h2>
      @if (state.config(); as config) {
        @if (config.presets.length) {
          <p class="hint">Pick a made-up applicant:</p>
          <ul class="presets">
            @for (p of config.presets; track p.id) {
              <li>
                <button type="button" [id]="'preset-' + p.id" (click)="preset(p)" [disabled]="busy()">{{ p.label }}</button>
                <span>{{ p.description }}
                  @if (expected[p.id]) { <small>Expected: {{ expected[p.id] }}.</small> }
                </span>
              </li>
            }
          </ul>
        }
      }
      <details>
        <summary>Or fill in your own</summary>
        <form (ngSubmit)="custom()" class="form">
          <label>Applicant name <input name="name" [(ngModel)]="name" required maxlength="100" autocomplete="off"></label>
          <label>Test SSN (must start with 9) <input name="ssn" [(ngModel)]="ssn" required maxlength="11" inputmode="numeric" autocomplete="off"></label>
          <label>Loan amount ($) <input name="amount" [(ngModel)]="amount" required inputmode="decimal"></label>
          <label>Term (months) <input name="term" [(ngModel)]="term" required inputmode="numeric"></label>
          <label>Collateral value ($) <input name="collateral" [(ngModel)]="collateral" required inputmode="decimal"></label>
          <label>Stated monthly income ($) <input name="income" [(ngModel)]="income" required inputmode="decimal"></label>
          <div><button type="submit" id="submit-custom" [disabled]="busy()">Submit application</button></div>
        </form>
        <p class="hint">All data is synthetic. Never type a real Social Security number: real ones are refused.</p>
      </details>
      @if (last()) {
        <p>
          <button type="button" class="secondary" id="resend" (click)="resend()" [disabled]="busy()">Send again with the same key</button>
          <small>Simulates a network retry. It must not create a second application.</small>
        </p>
      }
      <div role="status">
        @if (message()) {
          <p class="notice" [class.bad]="failed()">{{ message() }}
            @if (!failed() && last() && !busy()) { <a href="#trace">See the decision trace</a> }
          </p>
        }
      </div>
    </section>
  `,
})
export class SubmitComponent {
  protected readonly state = inject(State);
  private readonly api = inject(Api);
  protected readonly expected = EXPECTED;

  protected readonly busy = signal(false);
  protected readonly message = signal('');
  protected readonly failed = signal(false);
  protected readonly last = signal<{ key: string; body: SubmitRequest } | null>(null);

  protected name = 'Jordan Sample';
  protected ssn = '900-00-0042';
  protected amount = '18,000.00';
  protected term = '60';
  protected collateral = '22,000.00';
  protected income = '7,000.00';
  /** Keys of submissions whose outcome is unknown, by body, so a retry cannot create a second application. */
  private readonly unanswered = new Map<string, string>();

  constructor() {
    effect(() => {
      this.state.generation();
      untracked(() => { this.unanswered.clear(); this.last.set(null); this.message.set(''); });
    });
  }

  protected preset(p: Preset): void {
    const a = p.application;
    this.name = a.applicantName;
    this.ssn = a.ssn;
    this.amount = centsToInput(a.loanAmountCents);
    this.term = String(a.termMonths);
    this.collateral = centsToInput(a.collateralValueCents);
    this.income = centsToInput(a.statedMonthlyIncomeCents);
    this.submit(a);
  }

  protected custom(): void {
    const loanAmountCents = parseDollars(this.amount);
    const collateralValueCents = parseDollars(this.collateral);
    const statedMonthlyIncomeCents = parseDollars(this.income);
    const term = this.term.trim();
    if (loanAmountCents === null || collateralValueCents === null || statedMonthlyIncomeCents === null) {
      return this.fail('Enter every amount as dollars, for example 18,000.00 (at most two decimal places).');
    }
    if (loanAmountCents < 1) return this.fail('The loan amount must be at least $0.01.');
    if (collateralValueCents < 1) return this.fail('The collateral value must be at least $0.01.');
    if (statedMonthlyIncomeCents < 100) return this.fail('The stated monthly income must be at least $1.00.');
    if (!/^\d{1,4}$/.test(term) || Number(term) < 1) return this.fail('Enter the term as a whole number of months, 1 or more.');
    this.submit({
      applicantName: this.name.trim(), ssn: this.ssn.trim(), loanAmountCents, termMonths: Number(term),
      collateralValueCents, statedMonthlyIncomeCents,
    });
  }

  protected resend(): void {
    const last = this.last();
    if (last) this.send(last.key, last.body);
  }

  private submit(body: SubmitRequest): void {
    const signature = JSON.stringify(body);
    const key = this.unanswered.get(signature) ?? newKey();
    this.unanswered.set(signature, key);
    this.send(key, body);
  }

  private send(key: string, body: SubmitRequest): void {
    this.busy.set(true);
    this.failed.set(false);
    this.message.set('Pulling data and applying the rules…');
    this.api.submit(body, key).subscribe({
      next: response => {
        const { application: a, duplicate } = response.body!;
        this.busy.set(false);
        this.unanswered.delete(JSON.stringify(body));
        this.last.set({ key, body });
        this.message.set(duplicate
          ? `HTTP ${response.status}, duplicate: true. The server recognised the key and returned application #${a.id} again. Nothing new was created.`
          : `Application #${a.id} for ${a.applicantName}, ${money(a.loan.loanAmountCents)}: ${OUTCOME_LABEL[a.decision.result.outcome]}.`);
        this.state.show(a);
      },
      error: (e: HttpErrorResponse) => {
        this.busy.set(false);
        if (e.status !== 0 && e.status < 500) this.unanswered.delete(JSON.stringify(body));
        this.fail(errorText(e));
      },
    });
  }

  private fail(text: string): void {
    this.failed.set(true);
    this.message.set(text);
  }
}
