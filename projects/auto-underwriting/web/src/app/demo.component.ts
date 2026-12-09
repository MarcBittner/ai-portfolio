import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { Observable } from 'rxjs';
import { Api, errorText } from './api';
import { sourceLabel } from './format';
import { State } from './state';

@Component({
  selector: 'app-demo',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card" aria-labelledby="demo-h">
      <h2 id="demo-h">Break a data source</h2>
      <p class="hint">These switches affect the fake providers. Turn one off, then submit the clean applicant: it goes to a person instead of being guessed.</p>
      @for (p of state.providers(); track p.source) {
        <div class="provider" [attr.data-source]="p.source">
          <b>{{ sourceLabel(p.source) }}</b>
          <span class="badge" [class.Fail]="p.outage" [class.Pass]="!p.outage">{{ p.outage ? 'down' : 'up' }}</span>
          @if (p.failNext) { <small>next {{ p.failNext }} calls fail</small> }
          <div>
            <button type="button" class="secondary outage" [attr.aria-pressed]="p.outage" [attr.aria-label]="(p.outage ? 'Restore ' : 'Take down ') + sourceLabel(p.source)"
              (click)="set(p.source, { outage: !p.outage })">{{ p.outage ? 'Restore' : 'Take down' }}</button>
            <button type="button" class="secondary" [attr.aria-label]="'Fail the next 2 calls to ' + sourceLabel(p.source)"
              (click)="set(p.source, { failNext: 2 })">Fail next 2 calls</button>
            <label>Delay
              <select [attr.aria-label]="'Delay of ' + sourceLabel(p.source)" (change)="latency(p.source, $event)">
                @if (!delays.includes(p.latencyMs)) { <option [value]="p.latencyMs" [selected]="true">{{ p.latencyMs }} ms</option> }
                @for (ms of delays; track ms) { <option [value]="ms" [selected]="ms === p.latencyMs">{{ ms }} ms</option> }
              </select>
            </label>
          </div>
        </div>
      }
      <button type="button" id="reset" (click)="reset()">Reset demo data</button>
      <p class="notice bad" role="alert" [hidden]="!error()">{{ error() }}</p>
    </section>
  `,
})
export class DemoComponent {
  protected readonly state = inject(State);
  private readonly api = inject(Api);
  protected readonly sourceLabel = sourceLabel;
  protected readonly delays = [0, 100, 500, 1000, 5000];
  protected readonly error = signal('');

  protected set(source: string, change: { outage?: boolean; failNext?: number; latencyMs?: number }): void {
    this.run(this.api.setProvider(source, change), () => this.state.refresh());
  }

  protected latency(source: string, event: Event): void {
    this.set(source, { latencyMs: Number((event.target as HTMLSelectElement).value) });
  }

  protected reset(): void {
    this.run(this.api.reset(), () => this.state.cleared());
  }

  private run(request: Observable<unknown>, then: () => void): void {
    this.error.set('');
    request.subscribe({ next: then, error: (e: HttpErrorResponse) => this.error.set(errorText(e)) });
  }
}
