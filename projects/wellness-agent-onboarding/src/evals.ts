import { run } from './agent.ts';
import { CASES, EXPORTS, OWN } from './clients.ts';
import type { Case } from './clients.ts';
import { ingestRows } from './ingest.ts';
import { SETTING_KEYS } from './parts.ts';
import { Store } from './store.ts';
import type { ClientId, Settings } from './types.ts';

export type Result = { id: string; title: string; text: string; want: string; got: string; pass: boolean; cause: string[] };

function attempt(client: ClientId, settings: Settings, k: Case): { got: string; pass: boolean } {
  const store = new Store();
  if (client === 'spa') store.startSpa();
  const c = store.client(client);
  c.settings = settings;
  const read = ingestRows(EXPORTS[client], settings.columns, settings.plans);
  if (read.missing.length) return { got: `export not readable, no column "${read.missing[0]}"`, pass: false };
  c.rows = read.rows;
  const turn = run(store, client, k.member, k.text);
  const pass = turn.outcome === k.want && (!k.noMessage || turn.sent === 0);
  const got = `${turn.outcome}${turn.sent ? ', message sent' : ''}`;
  store.db.close();
  return { got, pass };
}

export function evaluate(client: ClientId, settings: Settings, released: Settings | null): Result[] {
  const base = released ?? OWN[client];
  const changed = SETTING_KEYS.filter((k) => JSON.stringify(settings[k]) !== JSON.stringify(base[k]));
  return CASES[client].map((k) => {
    const now = attempt(client, settings, k);
    let cause = now.pass ? [] : changed.filter((key) => attempt(client, { ...settings, [key]: base[key] }, k).pass);
    // No single setting explains it: shrink the changed ones to the set that is needed together.
    if (!now.pass && !cause.length && attempt(client, base, k).pass)
      cause = changed.reduce((set, key) => {
        const rest = set.filter((x) => x !== key);
        const undone = Object.fromEntries(rest.map((x) => [x, base[x]]));
        return attempt(client, { ...settings, ...undone }, k).pass ? rest : set;
      }, [...changed]);
    return { id: k.id, title: k.title, text: k.text, want: k.noMessage ? `${k.want}, nothing sent` : k.want, ...now, cause };
  });
}
