import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, errorText, newKey } from './api';
import { KIND_LABEL, STATUS_LABEL, duration, money, when } from './format';
import { ReviewActionKind, ReviewView } from './models';
import { State } from './state';

const MAX_CODES = 4;

@Component({
  selector: 'app-case',
  imports: [FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let c = review();
    <article class="case" [class.mine]="mine()" [attr.data-case]="c.id">
      <h3>Case #{{ c.id }}: {{ c.applicantName }}, {{ money(c.loanAmountCents) }} <span class="badge {{ c.status }}">{{ statusLabel[c.status] }}</span></h3>
      <p>{{ kindLabel[c.kind] }}.
        @for (reason of c.reasons; track $index) { <span class="chip">{{ state.caseReason(reason) }}</span> }
      </p>
      @if (c.resolvedBy) {
        <p>{{ statusLabel[c.status] }} by {{ c.resolvedBy }}@if (c.resolvedAt) {, {{ when(c.resolvedAt) }}}.</p>
      } @else {
        <p>
          @if (c.overdue) { <b class="bad-text">Overdue@if (sla() < 0) { by {{ duration(sla()) }}}</b> }
          @else if (sla() > 0) { Due in {{ duration(sla()) }} }
          @else { Due now }
          @if (c.firstReviewer) { · first step by <b>{{ c.firstReviewer }}</b>, someone else must finish }
          @else if (c.requiresSecondReviewer) { · approval needs two reviewers }
          @if (c.claimed) { · held by <b>{{ c.claimedBy }}</b> for <span class="n">{{ duration(lease()) }}</span> more }
        </p>
      }
      <button type="button" class="secondary" (click)="view()" [attr.aria-label]="'View decision for case #' + c.id">View decision</button>
      @if (!c.resolvedBy && !mine()) {
        <button type="button" class="claim" (click)="claim()" [disabled]="busy()" [attr.aria-label]="'Claim as ' + state.reviewer() + ', case #' + c.id">Claim as {{ state.reviewer() }}</button>
      }
      @if (mine()) {
        <div class="stack">
          <label>Reason (required, 10 to 500 characters)
            <textarea [ngModel]="reason()" (ngModelChange)="reason.set($event)" maxlength="500" rows="2"></textarea>
          </label>
          <fieldset>
            <legend>Decline reason codes (pick 1 to 4, only for declining)</legend>
            <div class="codes">
              @for (r of state.config()?.reasonCodes; track r.code) {
                <label class="check">
                  <input type="checkbox" [checked]="codes().includes(r.code)" [disabled]="codes().length >= max && !codes().includes(r.code)" (change)="toggle(r.code)">
                  {{ r.text }}
                </label>
              }
            </div>
          </fieldset>
          <div>
            <button type="button" class="approve" (click)="act('Approve')" [attr.aria-label]="'Approve case #' + c.id" [disabled]="busy() || !reasonOk()">Approve</button>
            <button type="button" class="decline" (click)="act('Decline')" [attr.aria-label]="'Decline case #' + c.id" [disabled]="busy() || !reasonOk() || !codes().length">Decline</button>
            <button type="button" class="secondary info" (click)="act('RequestInfo')" [attr.aria-label]="'Request information on case #' + c.id" [disabled]="busy() || !reasonOk()">Request information</button>
          </div>
        </div>
      }
      <div role="alert">@if (error()) { <p class="notice bad">{{ error() }}</p> }</div>
    </article>
  `,
})
export class CaseComponent {
  readonly review = input.required<ReviewView>();
  readonly done = output<string>();

  protected readonly state = inject(State);
  private readonly api = inject(Api);

  protected readonly kindLabel = KIND_LABEL;
  protected readonly statusLabel = STATUS_LABEL;
  protected readonly money = money;
  protected readonly when = when;
  protected readonly duration = duration;
  protected readonly max = MAX_CODES;

  protected readonly reason = signal('');
  protected readonly codes = signal<string[]>([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  private pending: { signature: string; key: string } | null = null;

  protected readonly sla = computed(() => Date.parse(this.review().slaDueAt) - this.state.now());
  protected readonly lease = computed(() => {
    const expires = this.review().leaseExpiresAt;
    return this.review().claimed && expires ? Math.max(0, Date.parse(expires) - this.state.now()) : 0;
  });
  // The server says whether a lease is live: a visitor's clock may be wrong.
  protected readonly mine = computed(() => this.review().claimed && this.review().claimedBy === this.state.reviewer());
  protected readonly reasonOk = computed(() => this.reason().trim().length >= 10);

  protected view(): void {
    this.state.select(this.review().applicationId);
    document.getElementById('trace')?.scrollIntoView();
  }

  protected toggle(code: string): void {
    this.codes.update(list => list.includes(code) ? list.filter(c => c !== code) : [...list, code]);
  }

  protected claim(): void {
    this.busy.set(true);
    this.error.set('');
    this.api.claim(this.review().id, this.state.reviewer()).subscribe({
      next: () => { this.busy.set(false); this.state.refresh(); },
      error: (e: HttpErrorResponse) => this.fail(e),
    });
  }

  protected act(action: ReviewActionKind): void {
    const id = this.review().id;
    const reviewer = this.state.reviewer();
    const reason = this.reason().trim();
    const codes = action === 'Decline' ? this.codes() : [];
    // A retry of the same action reuses its key, so a lost reply cannot apply it twice.
    const signature = JSON.stringify([reviewer, action, reason, codes, this.review().version]);
    if (this.pending?.signature !== signature) this.pending = { signature, key: newKey() };

    this.busy.set(true);
    this.error.set('');
    this.api.act(id, reviewer, this.pending.key, action, reason, codes).subscribe({
      next: updated => {
        this.busy.set(false);
        this.reason.set('');
        this.codes.set([]);
        this.done.emit(`Case #${id}: ${STATUS_LABEL[updated.status].toLowerCase()}.`);
        this.state.refresh();
      },
      error: (e: HttpErrorResponse) => this.fail(e),
    });
  }

  private fail(e: HttpErrorResponse): void {
    this.busy.set(false);
    this.error.set(errorText(e));
    this.state.refresh();
  }
}
