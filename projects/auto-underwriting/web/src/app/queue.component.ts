import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, errorText } from './api';
import { CaseComponent } from './case.component';
import { State } from './state';

@Component({
  selector: 'app-queue',
  imports: [FormsModule, CaseComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card" aria-labelledby="queue-h" id="queue">
      <h2 id="queue-h">Review queue ({{ open().length }} waiting)</h2>
      <p class="hint">Exceptions land here. A reviewer claims a case, which locks it for {{ lease() }}, then decides and says why.
        Overturning a decline takes two different people. The reviewer picker stands in for single sign-on.</p>
      <label>Acting as
        <select id="reviewer" [ngModel]="state.reviewer()" (ngModelChange)="state.reviewer.set($event)">
          @for (r of state.config()?.reviewers; track r) { <option [value]="r">{{ r }}</option> }
        </select>
      </label>
      <button type="button" id="claim-next" (click)="claimNext()" [disabled]="busy() || !state.reviewer()">Claim next case</button>
      <div role="status">@if (message()) { <p class="notice">{{ message() }}</p> }</div>
      @for (c of open(); track c.id) {
        <app-case [review]="c" (done)="message.set($event)" />
      } @empty {
        <p>Nothing is waiting. Submit <b>Thin credit file</b> or <b>Credit bureau down</b> to create a case.</p>
      }
      @if (resolved().length) {
        <details>
          <summary>Decided cases ({{ resolved().length }})</summary>
          @for (c of resolved(); track c.id) { <app-case [review]="c" /> }
        </details>
      }
    </section>
  `,
})
export class QueueComponent {
  protected readonly state = inject(State);
  private readonly api = inject(Api);

  protected readonly message = signal('');
  protected readonly busy = signal(false);
  protected readonly open = computed(() => this.state.reviews().filter(c => c.status !== 'Approved' && c.status !== 'Declined'));
  protected readonly resolved = computed(() => this.state.reviews().filter(c => c.status === 'Approved' || c.status === 'Declined'));
  protected readonly lease = computed(() => {
    const seconds = this.state.config()?.leaseSeconds ?? 0;
    return seconds % 60 === 0 ? `${seconds / 60} minutes` : `${seconds} seconds`;
  });

  constructor() {
    effect(() => {
      this.state.generation();
      untracked(() => this.message.set(''));
    });
  }

  protected claimNext(): void {
    const reviewer = this.state.reviewer();
    this.busy.set(true);
    this.api.claimNext(reviewer).subscribe({
      next: c => {
        this.busy.set(false);
        this.message.set(c ? `${reviewer} claimed case #${c.id} (${c.applicantName}).` : `Nothing for ${reviewer} to claim right now.`);
        if (c) this.state.select(c.applicationId);
        else this.state.refresh();
      },
      error: (e: HttpErrorResponse) => { this.busy.set(false); this.message.set(errorText(e)); },
    });
  }
}
