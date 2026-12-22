export {};

interface State {
  nextDaypart: string | null;
  stores: { id: string; name: string }[];
  screens: { id: string; storeId: string; zone: string }[];
  offline: string[];
  pacing: { advertiser: string; booked: number; scheduled: number; confirmed: number; released: number; makeGood: number; owed: number }[];
  notes: { daypart: string; text: string }[];
}
interface Avails {
  wantedPlays: number;
  fitPlays: number;
  cells: { storeId: string; daypart: string; wantedPlays: number; fitPlays: number; limit: string | null }[];
}
interface Loop {
  vendorName: string; loopSeconds: number; adSeconds: number;
  slots: { advertiser: string; secondsPerLoop: number }[];
}

const DAYPARTS = ['morning', 'midday', 'evening'];
const COLORS = ['#0b6bcb', '#d9822b', '#1f8a5f', '#8a4fbf', '#c23b55', '#4a6572'];
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const screenSelect = $<HTMLSelectElement>('screen');
const daypartSelect = $<HTMLSelectElement>('loop-daypart');
const form = $<HTMLFormElement>('form');
let state: State;

function el<K extends keyof HTMLElementTagNameMap>(tag: K, text = '', cls = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api<T>(url: string, body?: unknown): Promise<T> {
  const init = body === undefined ? undefined : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) };
  const res = await fetch(url, init);
  const data = await res.json();
  $('error').hidden = res.ok;
  if (!res.ok) {
    $('error').textContent = data.error;
    throw new Error(data.error);
  }
  return data as T;
}
const action = <T>(url: string) => api<T>(url, {});

function request() {
  const f = new FormData(form);
  const amount = Number(f.get('amount'));
  return {
    advertiser: String(f.get('advertiser')),
    category: String(f.get('category')),
    zone: String(f.get('zone')),
    region: String(f.get('region')),
    spotSeconds: Number(f.get('spotSeconds')),
    dayparts: DAYPARTS,
    goal: f.get('goalType') === 'plays' ? { type: 'plays', perDaypart: amount } : { type: 'share_of_loop', percent: amount },
    exclusive: f.has('exclusive'),
  };
}

function render(next: State) {
  state = next;
  $('clock').textContent = state.nextDaypart ? `Next: ${state.nextDaypart}` : 'Trading day over';
  $<HTMLButtonElement>('next').disabled = !state.nextDaypart;

  $('pacing').replaceChildren(
    ...state.pacing.map((p) => {
      const tr = el('tr');
      tr.append(...[p.advertiser, p.booked, p.scheduled, p.confirmed, p.released, p.makeGood, p.owed].map((v) => el('td', String(v))));
      return tr;
    }),
  );

  const chosen = screenSelect.value || 'N01-entrance';
  screenSelect.replaceChildren(
    ...state.screens.map((s) => {
      const name = state.stores.find((x) => x.id === s.storeId)!.name;
      const option = el('option', `${name}, ${s.zone}${state.offline.includes(s.id) ? ' (offline)' : ''}`);
      option.value = s.id;
      return option;
    }),
  );
  screenSelect.value = chosen;
  $('offline').textContent = state.offline.includes(chosen) ? 'Bring screen back' : 'Take screen offline';
  $('notes').replaceChildren(...[...state.notes].reverse().slice(0, 8).map((n) => el('li', `${n.daypart}: ${n.text}`)));
  void showLoop();
}

async function showLoop() {
  const loop = await api<Loop>(`/api/loop?screenId=${screenSelect.value}&daypart=${daypartSelect.value}`);
  const sold = loop.slots.reduce((n, s) => n + s.secondsPerLoop, 0);
  $('loop-title').textContent = `${loop.vendorName}: ${loop.loopSeconds} s loop, ${loop.adSeconds} s for ads, ${sold.toFixed(1)} s sold`;
  $('loop').replaceChildren(
    ...loop.slots.map((s, i) => {
      const bar = el('span');
      bar.style.width = `${(100 * s.secondsPerLoop) / loop.adSeconds}%`;
      bar.style.background = COLORS[i % COLORS.length]!;
      bar.title = s.advertiser;
      return bar;
    }),
  );
  $('loop-legend').replaceChildren(
    ...loop.slots.map((s, i) => {
      const li = el('li', `${s.advertiser}: ${s.secondsPerLoop.toFixed(1)} s per loop`);
      const swatch = el('span', '', 'swatch');
      swatch.style.background = COLORS[i % COLORS.length]!;
      li.prepend(swatch);
      return li;
    }),
  );
}

async function checkAvails() {
  const a = await api<Avails>('/api/avails', request());
  $('summary').textContent = `${a.fitPlays} of ${a.wantedPlays} wanted plays are available.`;
  $<HTMLButtonElement>('book').disabled = a.fitPlays === 0;
  const dayparts = DAYPARTS.filter((d) => a.cells.some((c) => c.daypart === d));
  const head = el('tr');
  head.append(el('th', 'Store'), ...dayparts.map((d) => el('th', d)));
  const rows = state.stores
    .filter((s) => a.cells.some((c) => c.storeId === s.id))
    .map((s) => {
      const tr = el('tr');
      tr.append(el('td', s.name));
      for (const d of dayparts) {
        const c = a.cells.find((x) => x.storeId === s.id && x.daypart === d)!;
        const cls = c.fitPlays === c.wantedPlays ? 'full' : c.fitPlays ? 'part' : 'none';
        tr.append(el('td', `${c.fitPlays}/${c.wantedPlays}${c.limit ? ` ${c.limit}` : ''}`, cls));
      }
      return tr;
    });
  $('avails').replaceChildren(head, ...rows);
}

function clearAvails() {
  $('avails').replaceChildren();
  $('summary').textContent = '';
  $<HTMLButtonElement>('book').disabled = true;
}

daypartSelect.replaceChildren(...DAYPARTS.map((d) => el('option', d)));
daypartSelect.value = 'midday';
daypartSelect.onchange = () => void showLoop();
screenSelect.onchange = () => render(state);
form.oninput = clearAvails;
form.onsubmit = (e) => {
  e.preventDefault();
  void checkAvails();
};
$('book').onclick = async () => {
  await api('/api/campaigns', request());
  clearAvails();
  render(await api<State>('/api/state'));
};
$('next').onclick = async () => {
  clearAvails();
  render(await action<State>('/api/day/next'));
};
$('reset').onclick = async () => {
  clearAvails();
  $('intent-json').hidden = true;
  form.reset();
  screenSelect.value = 'N01-entrance';
  daypartSelect.value = 'midday';
  render(await action<State>('/api/reset'));
};
$('offline').onclick = async () => {
  const screenId = screenSelect.value;
  render(await api<State>('/api/screens/offline', { screenId, offline: !state.offline.includes(screenId) }));
};
$('intent').onclick = async () => {
  const data = await api(`/vendor/${$<HTMLSelectElement>('vendor').value}/delivery-intent?daypart=${daypartSelect.value}`);
  $('intent-json').textContent = JSON.stringify(data, null, 1);
  $('intent-json').hidden = false;
};

render(await api<State>('/api/state'));
