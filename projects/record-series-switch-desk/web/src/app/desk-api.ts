import { Injectable } from '@angular/core';
import { Action, ExportVerdict, Lookup, Outcome, View } from './types';

const MAX_ACTIONS = 200;
const STORE = 'record-series-switch-desk';

export class Refused extends Error {}

interface Saved { key: string; actions: Action[] }

/**
 * The server keeps the sample in memory and may be stopped when idle. The browser keeps the list of actions,
 * so a server that lost the sample can build it again and the visitor goes on where they were.
 */
@Injectable({ providedIn: 'root' })
export class DeskApi {
  private saved: Saved = read();
  private opening?: Promise<void>;
  repeated = 0;

  async view(series: string): Promise<View> {
    return (await this.call(`/api/series/${encodeURIComponent(series)}`)).json();
  }

  async lookup(series: string, id: string): Promise<Lookup> {
    return (await this.call(`/api/series/${encodeURIComponent(series)}/records/${encodeURIComponent(id)}`)).json();
  }

  async text(path: string): Promise<string> {
    return (await this.call(path)).text();
  }

  async compare(oldExport: string, newExport: string): Promise<ExportVerdict> {
    return (await this.call('/api/compare', { oldExport, newExport })).json();
  }

  async act(action: Action): Promise<Outcome> {
    this.saved = stored() ?? this.saved; // Another tab of this browser may have added steps.
    if (this.saved.actions.length >= MAX_ACTIONS) throw new Refused('That is the limit of 200 actions on one sample. Press "Reset sample data" to go on.');
    const answer = await this.call('/api/actions', action);
    this.saved = stored() ?? this.saved;
    this.saved.actions.push(action);
    write(this.saved);
    return answer.json();
  }

  async reset(): Promise<void> {
    this.saved = { key: this.saved.key, actions: [] };
    write(this.saved);
    await this.open();
  }

  private open(): Promise<void> {
    this.saved = stored() ?? this.saved;
    this.opening ??= this.send('/api/workspace', { actions: this.saved.actions })
      .then(async (r) => {
        if (!r.ok) throw new Refused(await reason(r));
      })
      .finally(() => (this.opening = undefined));
    return this.opening;
  }

  private async call(path: string, body?: unknown): Promise<Response> {
    let answer = await this.send(path, body);
    if (answer.status === 410) {
      await this.open();
      this.repeated = this.saved.actions.length;
      answer = await this.send(path, body);
    }
    // A refused switch or a stopped copy is an outcome with steps, not an error.
    if (answer.ok || (answer.status === 409 && path === '/api/actions' && (await answer.clone().json()).steps)) return answer;
    throw new Refused(await reason(answer));
  }

  private async send(path: string, body?: unknown): Promise<Response> {
    try {
      return await fetch(path, {
        method: body === undefined ? 'GET' : 'POST',
        headers: { 'X-Workspace': this.saved.key, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new Refused('The server did not answer. Your steps are kept in this browser. Try again in a few seconds.');
    }
  }
}

async function reason(answer: Response): Promise<string> {
  try {
    return (await answer.json()).message ?? 'The server refused this.';
  } catch {
    return `The server answered with status ${answer.status}. Try again in a few seconds.`;
  }
}

function stored(): Saved | undefined {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE) ?? '') as Saved;
    if (/^[0-9a-f]{32}$/.test(saved.key) && Array.isArray(saved.actions)) return saved;
  } catch {
    // Nothing usable is stored.
  }
  return undefined;
}

function read(): Saved {
  const kept = stored();
  if (kept) return kept;
  const key = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('');
  const fresh = { key, actions: [] };
  write(fresh);
  return fresh;
}

function write(saved: Saved): void {
  try {
    localStorage.setItem(STORE, JSON.stringify(saved));
  } catch {
    // Storage is blocked: the sample still works until the server restarts.
  }
}
