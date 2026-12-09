import { HttpErrorResponse } from '@angular/common/http';
import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { EMPTY, Subject, catchError, exhaustMap, filter, forkJoin, interval, of, retry, startWith, switchMap, tap, timer } from 'rxjs';
import { Api, errorText } from './api';
import { ruleName, sourceLabel } from './format';
import { ApplicationDetail, ApplicationSummary, AuditEntry, Config, ProviderSettings, ReviewView, Rules } from './models';

const POLL_MS = 3000;

/** What the page shows, kept fresh by one polling loop. */
@Injectable({ providedIn: 'root' })
export class State {
  private readonly api = inject(Api);
  private readonly destroyRef = inject(DestroyRef);
  private readonly refreshNow = new Subject<void>();

  readonly config = signal<Config | null>(null);
  readonly rules = signal<Rules | null>(null);
  readonly applications = signal<ApplicationSummary[]>([]);
  readonly reviews = signal<ReviewView[]>([]);
  readonly audit = signal<AuditEntry[]>([]);
  readonly providers = signal<ProviderSettings[]>([]);
  readonly selectedId = signal<number | null>(null);
  private readonly detail = signal<ApplicationDetail | null>(null);
  readonly selected = computed(() => {
    const d = this.detail();
    return d && d.id === this.selectedId() ? d : null;
  });
  readonly reviewer = signal('');
  readonly problem = signal('');
  readonly now = signal(Date.now());
  /** Bumped by a demo reset so that components drop what they remember about deleted records. */
  readonly generation = signal(0);

  private readonly reasonTexts = computed(() => new Map(this.config()?.reasonCodes.map(r => [r.code, r.text])));
  private readonly metrics = computed(() => new Map(this.rules()?.current.rules.map(r => [r.id, r])));

  reasonText(code: string): string {
    return this.reasonTexts().get(code) ?? code;
  }

  /** A case reason is a rule id, "unavailable:<source>", or the text a reviewer typed when asking for an override. */
  caseReason(reason: string): string {
    if (reason.startsWith('unavailable:')) return `${sourceLabel(reason.slice('unavailable:'.length))} did not answer`;
    const rule = this.rule(reason);
    return rule ? ruleName(rule.name) : reason;
  }

  rule(id: string) {
    return this.metrics().get(id);
  }

  start(): void {
    interval(1000).pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => this.now.set(Date.now()));

    forkJoin({ config: this.api.config(), rules: this.api.rules() }).pipe(
      retry({ delay: (e: HttpErrorResponse) => { this.problem.set(errorText(e)); return timer(POLL_MS); } }),
      tap(({ config, rules }) => {
        this.config.set(config);
        this.rules.set(rules);
        this.reviewer.set(config.reviewers[0] ?? '');
      }),
      // One round of requests per tick, never two in flight; a user action restarts the timer so its result shows at once.
      switchMap(() => this.refreshNow.pipe(startWith(undefined))),
      switchMap(() => timer(0, POLL_MS).pipe(
        filter(() => !document.hidden),
        exhaustMap(() => this.load()),
      )),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(data => {
      this.problem.set('');
      this.applications.set(data.applications);
      this.reviews.set(data.reviews);
      this.audit.set(data.audit);
      this.providers.set(data.providers);
      this.detail.set(data.detail);
      if (this.selectedId() === null && data.applications.length) this.select(data.applications[0].id);
    });
  }

  select(id: number): void {
    this.selectedId.set(id);
    this.refresh();
  }

  show(application: ApplicationDetail): void {
    this.detail.set(application);
    this.select(application.id);
  }

  refresh(): void {
    this.refreshNow.next();
  }

  cleared(): void {
    this.selectedId.set(null);
    this.detail.set(null);
    this.generation.update(g => g + 1);
    this.refresh();
  }

  private load() {
    const id = this.selectedId();
    return forkJoin({
      applications: this.api.applications(),
      reviews: this.api.reviews(),
      audit: this.api.audit(),
      providers: this.config()?.demo ? this.api.providers() : of([]),
      // The selected application may have just been removed by a reset.
      detail: id === null ? of(null) : this.api.application(id).pipe(
        catchError(e => {
          if (e.status !== 404) throw e;
          this.selectedId.set(null);
          return of(null);
        }),
      ),
    }).pipe(catchError((e: HttpErrorResponse) => { this.problem.set(errorText(e)); return EMPTY; }));
  }
}
