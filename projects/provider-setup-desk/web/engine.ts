export type Utility = 'electric' | 'gas' | 'water' | 'internet';
export const UTILITIES: Utility[] = ['electric', 'gas', 'water', 'internet'];
export type Fault = 'none' | 'lost-reply' | 'page-changed' | 'outage' | 'bad-address';
export const FAULTS: Record<Fault, string> = {
  'none': 'Works',
  'lost-reply': 'Order is taken, the reply is lost',
  'page-changed': 'Provider renamed a field',
  'outage': 'Provider site is down',
  'bad-address': 'Provider rejects the address',
};
export const PROVIDERS: Record<Utility, { name: string; field: string; renamed: string }> = {
  electric: { name: 'Northline Power', field: 'service_date', renamed: 'start_on' },
  gas: { name: 'Copper Flame Gas', field: 'move_in', renamed: 'activation_date' },
  water: { name: 'Three Rivers Water', field: 'begin_date', renamed: 'turn_on_date' },
  internet: { name: 'Lumen Lane Fiber', field: 'install_day', renamed: 'visit_date' },
};
export const PAGE_FIELDS = (u: Utility) => ['account_holder', 'notes', PROVIDERS[u].renamed, 'promo_code'];
export const MAX_TRIES = 3;

export interface Tenant { name: string; email: string; address: string; unit: string; date: string; services: Utility[] }
export type Status = 'queued' | 'done' | 'retrying' | 'broken' | 'needs-person' | 'needs-tenant';
export interface Job {
  id: string; utility: Utility; key: string; status: Status; tries: number; fault: Fault;
  confirmation?: string; log: string[];
}
export interface World {
  tenant: Tenant | null;
  jobs: Job[];
  orders: Record<string, string>;
  selectors: Record<Utility, string>;
  faults: Record<Utility, Fault>;
}

export const newWorld = (faults?: Partial<Record<Utility, Fault>>): World => ({
  tenant: null, jobs: [], orders: {},
  selectors: Object.fromEntries(UTILITIES.map((u) => [u, PROVIDERS[u].field])) as Record<Utility, string>,
  faults: { electric: 'lost-reply', gas: 'page-changed', water: 'none', internet: 'outage', ...faults },
});

export function validate(t: Tenant, today: string): Partial<Record<keyof Tenant, string>> {
  const e: Partial<Record<keyof Tenant, string>> = {};
  if (t.name.trim().length < 2) e.name = 'Enter your full name.';
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(t.email)) e.email = 'Enter an email like sam@example.com.';
  if (!/^\d+\s+\S+/.test(t.address.trim())) e.address = 'Enter a street number and street name.';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(t.date) || t.date < today) e.date = 'Pick today or a later date.';
  if (!t.services.length) e.services = 'Pick at least one service.';
  return e;
}

const norm = (s: string) => s.trim().toLowerCase().replace(/\s+/g, ' ');
export const orderKey = (t: Tenant, u: Utility) => [u, norm(t.address), norm(t.unit), t.date].join('|');

export function submit(w: World, t: Tenant): World {
  const jobs = t.services.map((u): Job => {
    const key = orderKey(t, u);
    const old = w.jobs.find((j) => j.key === key);
    if (old) return { ...old, log: [...old.log, 'Form sent again: same address and date, kept the one job.'] };
    return { id: `${u}-${key}`, utility: u, key, status: 'queued', tries: 0, fault: w.faults[u], log: ['Job created from the move-in form.'] };
  });
  return { ...w, tenant: t, jobs };
}

const confirmationFor = (key: string) => {
  let h = 2166136261;
  for (const c of key) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return (h >>> 0).toString(36).toUpperCase().padStart(7, '0');
};

export function attempt(w: World, id: string): World {
  const job = w.jobs.find((j) => j.id === id);
  if (!job || job.status === 'done' || job.status === 'needs-tenant') return w;
  const u = job.utility;
  const orders = { ...w.orders };
  const tries = job.tries + 1;
  const log = [...job.log];
  const end = (status: Status, line: string, more: Partial<Job> = {}): World => ({
    ...w, orders,
    jobs: w.jobs.map((j) => (j.id === id ? { ...job, ...more, status, tries, log: [...log, `Try ${tries}: ${line}`] } : j)),
  });
  if (job.fault === 'outage' && tries < MAX_TRIES) return end('retrying', 'site did not answer (503). Waiting before the next try.');
  if (job.fault === 'outage') return end('needs-person', 'site still down. Handed to a person with the form filled in.');
  if (job.fault === 'bad-address') return end('needs-tenant', 'address not found by the provider. Retrying cannot fix this, so the tenant is asked.');
  const found = orders[job.key];
  if (found) return end('done', `looked up the account first and found order ${found}. Not sent twice.`, { confirmation: found });
  if (job.fault === 'page-changed' && w.selectors[u] !== PROVIDERS[u].renamed) {
    return end('broken', `step "fill start date" failed: no field named "${w.selectors[u]}".`);
  }
  const confirmation = confirmationFor(job.key);
  orders[job.key] = confirmation;
  if (job.fault === 'lost-reply' && tries === 1) return end('retrying', 'order sent, no confirmation came back. Unknown is not failed.');
  return end('done', `order confirmed, ${confirmation}.`, { confirmation });
}

export const runnable = (j: Job) => j.status === 'queued' || j.status === 'retrying';

export function runAll(w: World): World {
  for (let pass = 0; pass < MAX_TRIES; pass++) {
    for (const j of w.jobs.filter(runnable)) w = attempt(w, j.id);
  }
  return w;
}

export function repair(w: World, u: Utility, field: string, role: 'tenant' | 'operations'): { world: World; error?: string } {
  if (role !== 'operations') return { world: w, error: 'Only the operations role can change an automation.' };
  if (field !== PROVIDERS[u].renamed) {
    return { world: w, error: `Replay on the recorded page failed: "${field}" does not take a date. Nothing was saved.` };
  }
  const jobs = w.jobs.map((j) => (j.utility === u && j.status === 'broken'
    ? { ...j, status: 'queued' as Status, log: [...j.log, `Operations pointed the date step at "${field}" after a passing replay.`] } : j));
  return { world: { ...w, jobs, selectors: { ...w.selectors, [u]: field } } };
}

export const summary = (w: World) => ({
  total: w.jobs.length,
  done: w.jobs.filter((j) => j.status === 'done').length,
  open: w.jobs.filter((j) => j.status !== 'done'),
  tries: w.jobs.reduce((n, j) => n + j.tries, 0),
  orders: w.jobs.filter((j) => w.orders[j.key]).length,
});
