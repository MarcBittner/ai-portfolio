import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  ApplicationDetail, ApplicationSummary, AuditEntry, Config, ProviderSettings, ReplayResponse, ReviewActionKind, ReviewView,
  Rules, SubmitRequest, SubmitResponse,
} from './models';

const ERROR_TEXT: Record<string, string> = {
  four_eyes: 'Four-eyes rule: you took the first step on this case, so a different reviewer must take it from here. Switch "Acting as".',
  claimed: 'Another reviewer is working on this case. It frees up when their time runs out.',
  not_claimed: 'Your claim has run out (or was never made). Claim the case again, then act.',
  already_resolved: 'This case has already been decided.',
  conflict: 'Someone else changed this case at the same moment. Check it again and retry.',
  not_declined: 'Only an automatic decline can be overridden.',
  override_exists: 'An override has already been requested for this application.',
  idempotency_key_reuse: 'That request key was already used for a different application.',
  demo_cap: 'The demo is full. Press "Reset demo data" and try again.',
};

export function errorText(e: HttpErrorResponse): string {
  const body = e.error;
  const known = typeof body?.code === 'string' ? ERROR_TEXT[body.code] : undefined;
  if (known) return known;
  if (body?.message) return body.message;
  if (body?.errors) return Object.values(body.errors).flat().join(' ');
  if (e.status === 429) return 'Too many requests: wait a minute and try again.';
  if (e.status === 0) return 'Cannot reach the server.';
  return body?.detail ?? body?.title ?? `The request failed (HTTP ${e.status}).`;
}

// Not crypto.randomUUID: it is missing on pages served over plain HTTP.
export const newKey = (): string =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');

@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);

  config() { return this.http.get<Config>('/api/config'); }
  rules() { return this.http.get<Rules>('/api/rules'); }
  applications() { return this.http.get<ApplicationSummary[]>('/api/applications'); }
  application(id: number) { return this.http.get<ApplicationDetail>(`/api/applications/${id}`); }
  reviews() { return this.http.get<ReviewView[]>('/api/reviews'); }
  audit() { return this.http.get<AuditEntry[]>('/api/audit'); }

  submit(body: SubmitRequest, key: string) {
    return this.http.post<SubmitResponse>('/api/applications', body, { headers: { 'Idempotency-Key': key }, observe: 'response' });
  }

  replay(id: number) { return this.http.post<ReplayResponse>(`/api/applications/${id}/replay`, {}); }

  override(id: number, reviewer: string, reason: string) {
    return this.http.post<ReviewView>(`/api/applications/${id}/override`, { reason }, { headers: { 'X-Reviewer': reviewer } });
  }

  claimNext(reviewer: string) {
    return this.http.post<ReviewView | null>('/api/reviews/claim-next', {}, { headers: { 'X-Reviewer': reviewer } });
  }

  claim(caseId: number, reviewer: string) {
    return this.http.post<ReviewView>(`/api/reviews/${caseId}/claim`, {}, { headers: { 'X-Reviewer': reviewer } });
  }

  act(caseId: number, reviewer: string, key: string, action: ReviewActionKind, reason: string, reasonCodes: string[]) {
    return this.http.post<ReviewView>(`/api/reviews/${caseId}/actions`, { action, reason, reasonCodes },
      { headers: { 'X-Reviewer': reviewer, 'Idempotency-Key': key } });
  }

  providers() { return this.http.get<ProviderSettings[]>('/api/demo/providers'); }

  setProvider(source: string, change: Partial<Omit<ProviderSettings, 'source'>>) {
    return this.http.post<ProviderSettings>(`/api/demo/providers/${encodeURIComponent(source)}`, change);
  }

  reset() { return this.http.post('/api/demo/reset', {}); }
}
