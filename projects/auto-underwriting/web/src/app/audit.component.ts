import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { when } from './format';
import { State } from './state';

@Component({
  selector: 'app-audit',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card" aria-labelledby="audit-h">
      <h2 id="audit-h">Audit log</h2>
      <p class="hint">Every step, by the system or a person, newest first. Entries are only ever added@if (state.config()?.demo) { (except demo reset)}.</p>
      <div class="scroll tall" tabindex="0" role="region" aria-label="Audit entries">
        <table id="audit">
          <thead><tr><th>When</th><th>Application</th><th>Case</th><th>Who</th><th>What</th><th>Detail</th></tr></thead>
          <tbody>
            @for (e of state.audit(); track e.id) {
              <tr>
                <td class="nowrap">{{ when(e.at) }}</td>
                <td><button type="button" class="link" (click)="state.select(e.applicationId)">#{{ e.applicationId }}</button></td>
                <td>{{ e.caseId === null ? '' : '#' + e.caseId }}</td>
                <td>{{ e.actor }}</td>
                <td class="nowrap">{{ e.action.replaceAll('_', ' ') }}</td>
                <td>{{ e.detail }}</td>
              </tr>
            } @empty {
              <tr><td colspan="6">Nothing yet.</td></tr>
            }
          </tbody>
        </table>
      </div>
    </section>
  `,
})
export class AuditComponent {
  protected readonly state = inject(State);
  protected readonly when = when;
}
