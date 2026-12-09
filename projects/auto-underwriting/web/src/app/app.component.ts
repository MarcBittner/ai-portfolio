import { ChangeDetectionStrategy, Component, OnInit, inject } from '@angular/core';
import { AuditComponent } from './audit.component';
import { DemoComponent } from './demo.component';
import { QueueComponent } from './queue.component';
import { RulesComponent } from './rules.component';
import { State } from './state';
import { SubmitComponent } from './submit.component';
import { TraceComponent } from './trace.component';

@Component({
  selector: 'app-root',
  imports: [SubmitComponent, TraceComponent, QueueComponent, DemoComponent, AuditComponent, RulesComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header>
      <h1>Automated underwriting</h1>
      <p class="lead">Pull data, apply rules, render a decision, route exceptions for review.</p>
      <p class="meta">
        <a id="code-link" href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/auto-underwriting" target="_blank" rel="noopener">Code on GitHub</a>
        · All people and data here are synthetic.
        @if (state.config(); as c) { · ASP.NET Core 8, {{ c.store === 'sqlserver' ? 'SQL Server' : 'in-memory store' }}, Angular }
      </p>
    </header>
    @if (state.offline()) { <p class="notice bad" role="alert">Cannot reach the server. Retrying…</p> }
    <main>
      <section class="card">
        <h2>Try this (about 3 minutes)</h2>
        <ol>
          <li>Press <b>the clean applicant</b>: it is approved, and the trace shows every step.</li>
          <li>Try the <b>high debt</b> one: declined, with the reasons the applicant would be told.</li>
          <li>Try the <b>bureau outage</b> or <b>identity mismatch</b>: nothing is guessed, a case lands in the review queue.</li>
          <li><b>Claim</b> that case and decide it. Then check the audit log.</li>
          <li>On the declined application, <b>request an override</b>, then try to approve it yourself: a second person has to.</li>
        </ol>
      </section>
      <div class="columns">
        <div>
          <app-submit />
          @if (state.config()?.demo) { <app-demo /> }
          <app-queue />
        </div>
        <div><app-trace /></div>
      </div>
      <app-audit />
      <app-rules />
    </main>
  `,
})
export class AppComponent implements OnInit {
  protected readonly state = inject(State);

  ngOnInit(): void {
    this.state.start();
  }
}
