import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

export type Role = 'clerk' | 'approver' | 'payroll';
export type ActionType = 'promotion' | 'housing' | 'special';
export type Status = 'draft' | 'returned' | 'submitted' | 'approved' | 'posted';

export interface Impact {
  monthlyCents: number; backDays: number; backCents: number; currentDays: number; currentCents: number; dueCents: number;
}
export interface PayAction {
  id: string; type: ActionType; typeLabel: string; payItem: string; requiredDocument: string; status: Status;
  member: { id: string; name: string; unit: string };
  oldCents: number; newCents: number; effective: string; document: string | null; submittedBy: string | null; version: number;
  blockers: { submit?: string; approve?: string };
  impact: Impact;
}
export interface Queue { period: string; payRun: { count: number; totalCents: number } | null; actions: PayAction[]; }
export interface Member { id: string; name: string; unit: string; current: Record<ActionType, number>; }
export interface Change { memberId: string; type: ActionType; newCents: number; effective: string; }
export interface HistoryEntry { actor: string; event: string; at: string; }
export interface PayRunResult { period: string; repeated: boolean; count: number; totalCents: number; }
export interface Session { token: string; name: string; role: Role; }

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  private token = '';

  async signIn(role: Role): Promise<Session> {
    const session = await this.send<Session>('POST', '/api/session', { role });
    this.token = session.token;
    return session;
  }

  queue() { return this.send<Queue>('GET', '/api/actions'); }
  members() { return this.send<Member[]>('GET', '/api/members'); }
  history(id: string) { return this.send<HistoryEntry[]>('GET', `/api/actions/${id}/history`); }
  preview(change: Change) { return this.send<Impact & { oldCents: number }>('POST', '/api/preview', change); }
  create(change: Change) { return this.send<PayAction>('POST', '/api/actions', change); }
  act(action: PayAction, verb: 'document' | 'submit' | 'approve' | 'return', reason?: string) {
    return this.send<PayAction>('POST', `/api/actions/${action.id}/${verb}`, { version: action.version, reason });
  }
  payRun() { return this.send<PayRunResult>('POST', '/api/pay-run', {}); }
  reset() { return this.send<{ ok: boolean }>('POST', '/api/reset', {}); }

  private async send<T>(method: string, url: string, body?: unknown): Promise<T> {
    try {
      return await firstValueFrom(this.http.request<T>(method, url, { body, headers: { authorization: `Bearer ${this.token}` } }));
    } catch (error) {
      const message = error instanceof HttpErrorResponse ? error.error?.error : undefined;
      throw new Error(message || 'The server could not be reached.');
    }
  }
}
