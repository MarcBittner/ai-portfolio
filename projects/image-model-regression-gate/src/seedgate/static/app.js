const $ = (id) => document.getElementById(id);
const SAMPLE = { change: { attention: true, cache: 4, decode: true }, allowed_loss: 3, upkeep: 25, seeds: {}, cell: 'base:T4' };
const KEY = 'image-model-regression-gate';
const PART = { attention: 'half-precision attention', cache: 'step cache', decode: 'half-precision decoder' };
const WORD = { pass: 'Pass', block: 'Blocked', more: 'Needs more seeds' };

let setup, state, run, busy = false, turn = 0;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (k in node && k !== 'list') node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return node;
}
const money = (x) => (x < 0 ? '−$' : '$') + Math.abs(Math.round(x)).toLocaleString('en-US');
const minutes = (ms) => (ms < 60000 ? '1 min' : Math.round(ms / 60000).toLocaleString('en-US') + ' min');
const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;
const names = (parts) => parts.map((p) => PART[p]).join(' and ');
const pairName = (cell) => {
  const [e, g] = cell.split(':');
  return `${setup.endpoints.find((x) => x.id === e).name} on ${g}`;
};

async function call(path, body) {
  let reply;
  try {
    reply = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(60000) } : {
      signal: AbortSignal.timeout(60000), method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error('The server did not answer. Your settings are kept: press the button again.');
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok) throw new Error(data?.detail || `The server answered ${reply.status}. Try again.`);
  return data;
}

/* One job at a time. A newer change of the inputs makes an older answer worthless. */
async function work(label, job) {
  const mine = ++turn;
  busy = true;
  $('error').hidden = true;
  if (label) $('verdict-line').textContent = label;
  buttons();
  try {
    await job(() => mine === turn);
  } catch (err) {
    if (mine === turn) { $('error').textContent = err.message; $('error').hidden = false; }
  }
  if (mine === turn) { busy = false; if (run) verdict(); else $('verdict-line').textContent = 'Not started yet'; buttons(); }
}

const gate = () => ({ change: state.change, allowed_loss: state.allowed_loss });
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window */ } };

function load() {
  try {
    const old = JSON.parse(localStorage.getItem(KEY));
    const c = old.change, within = (v, lo, hi) => typeof v === 'number' && v >= lo && v <= hi;
    if (typeof c.attention === 'boolean' && typeof c.decode === 'boolean' && [0, 2, 3, 4, 5, 6].includes(c.cache)
      && within(old.allowed_loss, 0.5, 20) && within(old.upkeep, 0, 10000) && setup.cells.includes(old.cell)
      && Object.entries(old.seeds).every(([k, n]) => setup.cells.includes(k) && setup.rounds.includes(n))) return old;
  } catch { /* unreadable: start from the sample */ }
  return structuredClone(SAMPLE);
}

function inputs() {
  $('attention').checked = state.change.attention;
  $('decode').checked = state.change.decode;
  $('cache-on').checked = state.change.cache > 0;
  $('cache').value = state.change.cache || 4;
  $('cache').disabled = !state.change.cache;
  $('allowed').value = state.allowed_loss;
}

async function measure(current) {
  const got = await call('/api/run', { ...gate(), seeds: state.seeds });
  if (!current()) return false;
  run = got;
  save();
  grid();
  return true;
}

function start() {
  state.seeds = {};
  clearPlan();
  return work('Running 8 seeds on each pair…', async (current) => {
    if (await measure(current)) await detail(current);
  });
}

const open = () => run.rows.filter((r) => r.next);
const stuck = () => run.rows.filter((r) => r.state !== 'pass');

async function round(current) {
  for (const r of open()) state.seeds[r.cell] = r.next;
  return measure(current);
}

function oneRound() {
  return work(`Running ${Math.min(...open().map((r) => r.next))} seeds on ${plural(open().length, 'open pair')}…`, async (current) => {
    if (await round(current)) await detail(current);
  });
}

function untilDecided() {
  return work(null, async (current) => {
    while (open().length) {
      $('verdict-line').textContent = `Running more seeds on ${plural(open().length, 'open pair')}…`;
      if (!(await round(current))) return;
      spent();
    }
    await detail(current);
  });
}

function buttons() {
  const main = $('main-action'), one = $('one-round');
  $('reset').disabled = false;
  if (!run) { main.disabled = busy; main.textContent = 'Run the first 8 seeds'; one.hidden = true; return; }
  const left = open().length;
  one.hidden = !left;
  one.disabled = main.disabled = busy;
  main.hidden = !left && !stuck().length;
  main.textContent = left ? 'Run until decided' : 'Find the cause';
  document.querySelectorAll('.plan-button').forEach((b) => { b.disabled = busy; });
}

function spent() {
  const used = run.rows.reduce((s, r) => s + r.runner_ms, 0);
  $('spent').textContent = `GPU time for this decision: ${minutes(used)}. A fixed plan of ${setup.rounds.at(-1)} seeds on every pair takes ${minutes(run.fixed_ms)}.`;
}

function verdict() {
  const blocked = run.rows.filter((r) => r.state === 'block').length;
  const left = open().length;
  const person = run.rows.filter((r) => r.state === 'more' && !r.next).length;
  const saved = run.rows.reduce((s, r) => s + r.saved, 0);
  const nothing = !state.change.attention && !state.change.cache && !state.change.decode;
  $('verdict').className = blocked ? 'block' : left || person ? 'more' : 'pass';
  const parts = [];
  if (left) parts.push(`${left} still open`);
  if (person) parts.push(`${person} too close to call`);
  const rest = parts.length ? `, ${parts.join(', ')}` : '';
  $('verdict-line').textContent = nothing ? 'Nothing is switched on, so old and new are the same code.'
    : blocked ? `Do not merge as it is: ${plural(blocked, 'pair')} blocked${rest}`
    : parts.length ? `Not decided yet: ${parts.join(', ')}`
    : `Merge: the likely loss is within ${state.allowed_loss} points on all ${run.rows.length} pairs`;
  const missed = run.rows.filter((r) => r.state === 'block' && !r.golden_moved);
  const falseAlarm = run.rows.filter((r) => r.state === 'pass' && r.golden_moved);
  const said = [];
  if (missed.length) said.push(`A pixel check on four seeds sees no change on ${missed.map((r) => pairName(r.cell)).join(', ')}, which is blocked here.`);
  if (falseAlarm.length) said.push(`A pixel check would stop ${plural(falseAlarm.length, 'pair')} that ${falseAlarm.length === 1 ? 'passes' : 'pass'} here.`);
  if (!nothing) said.push(`Shipped everywhere, the change saves ${money(saved)} of GPU time a day.`);
  $('verdict-more').textContent = said.join(' ');
  spent();
}

function grid() {
  const row = Object.fromEntries(run.rows.map((r) => [r.cell, r]));
  const cell = (e, g) => {
    const r = row[`${e.id}:${g.id}`];
    if (!r) return el('td', { className: 'quiet none' }, 'not served');
    const off = (r.state === 'block' && !r.golden_moved) || (r.state === 'pass' && r.golden_moved > 0);
    return el('td', {}, el('button', {
      className: `pair ${r.state}`, 'aria-pressed': String(r.cell === state.cell), onclick: () => show(r.cell),
    }, el('span', { className: 'phone' }, g.id), el('b', {}, r.state === 'more' && !r.next ? 'Too close to call' : WORD[r.state]),
    el('span', {}, r.why),
    el('span', { className: off ? 'golden-off' : '' }, r.golden_moved ? `pixel check: ${r.golden_moved} of ${setup.golden_seeds} moved` : 'pixel check: no change'),
    el('span', { className: 'quiet' }, `${r.n} seeds`)));
  };
  $('grid').replaceChildren(
    el('thead', {}, el('tr', {}, el('th', {}, 'Model'), setup.gpus.map((g) => el('th', {}, `${g.id} `, el('span', { className: 'quiet' }, `half = ${g.half}`))))),
    el('tbody', {}, setup.endpoints.map((e) => el('tr', {}, el('th', {}, e.name, el('div', { className: 'quiet' }, `${e.steps} steps`)), setup.gpus.map((g) => cell(e, g))))),
  );
}

function show(cell) {
  state.cell = cell;
  save();
  grid();
  $('detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
  detail().catch((err) => { $('error').textContent = err.message; $('error').hidden = false; });
}

function axis(r) {
  const NS = 'http://www.w3.org/2000/svg', limit = state.allowed_loss;
  const lo = Math.min(-1, r.low, 0) - 0.5, hi = Math.max(limit * 1.6, r.high) + 0.5;
  const x = (v) => 10 + (980 * (v - lo)) / (hi - lo);
  const make = (tag, at, text) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(at)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    return n;
  };
  const colour = { pass: '#14663a', block: '#a3180f', more: '#c98a00' }[r.reason === 'quality' || r.state === 'more' ? r.state : 'more'];
  const svg = make('svg', { viewBox: '0 0 1000 64', class: 'axis', role: 'img', preserveAspectRatio: 'none',
    'aria-label': `Quality lost: between ${r.low.toFixed(1)} and ${r.high.toFixed(1)} points, ${limit} allowed` });
  svg.append(
    make('rect', { x: x(limit), y: 6, width: Math.max(0, 1000 - x(limit)), height: 40, fill: '#fdeae8' }),
    make('line', { x1: x(0), x2: x(0), y1: 6, y2: 46, stroke: '#aab2bd', 'stroke-width': 2 }),
    make('line', { x1: x(limit), x2: x(limit), y1: 2, y2: 50, stroke: '#a3180f', 'stroke-width': 3 }),
    make('rect', { x: x(r.low), y: 21, width: Math.max(3, x(r.high) - x(r.low)), height: 10, rx: 3, fill: colour }),
    make('rect', { x: x(r.loss) - 3, y: 12, width: 6, height: 28, fill: '#14181f' }),
  );
  return el('div', {}, svg, el('p', { className: 'quiet' },
    `Black mark: average loss, ${r.loss.toFixed(1)} points. Bar: what the loss can still be, ${r.low.toFixed(1)} to ${r.high.toFixed(1)}. `
    + `Red line: the ${limit} points you allow. The bar must end left of the line to pass and start right of it to block.`));
}

function picture(side, data, label, bad) {
  const canvas = el('canvas', { width: side, height: side, className: bad ? 'bad' : '', role: 'img', 'aria-label': label });
  const raw = atob(data), image = new ImageData(side, side);
  for (let i = 0; i < side * side; i++) {
    for (let c = 0; c < 3; c++) image.data[4 * i + c] = raw.charCodeAt(3 * i + c);
    image.data[4 * i + 3] = 255;
  }
  canvas.getContext('2d').putImageData(image, 0, 0);
  return canvas;
}

function strip(data) {
  return el('div', { className: 'strip' }, data.pictures.map((p) => el('figure', {},
    picture(data.side, p.old, `old code, seed ${p.seed}, ${p.prompt}`), picture(data.side, p.new, `new code, seed ${p.seed}, ${p.prompt}`, p.broken),
    el('figcaption', {}, `seed ${p.seed}: `, p.broken ? el('b', { className: 't-block' }, 'black') : p.new_quality.toFixed(0),
      p.old_quality === null ? ' (old also broke)' : `, was ${p.old_quality.toFixed(0)}`))));
}

let detailTurn = 0;
async function detail(current = () => true) {
  const mine = ++detailTurn, cell = state.cell, r = run.rows.find((x) => x.cell === cell);
  const data = await call('/api/pictures', { ...gate(), cell });
  if (mine !== detailTurn || !current()) return;
  const more = el('div');
  const box = $('detail');
  const range = r.reason === 'range' || r.reason === 'broken';
  box.replaceChildren(
    el('h2', {}, `${pairName(cell)}: `, el('span', { className: `t-${r.state}` }, r.why)),
    range ? el('p', {}, 'This GPU has no bf16, so “half precision” means fp16, which ends at 65,504. The decoder squares '
      + `its values, and the largest square is ${r.reason === 'broken' ? 'past' : 'close to'} that. One step further it becomes infinity and the whole picture turns black. `
      + `The gate blocks from ${setup.range_limit * 100}% of the range on, because a break that rare would slip past a few seeds.`) : null,
    r.low === null ? null : axis(r),
    el('h3', {}, 'First eight seeds: old code above, new code below'),
    strip(data),
    el('p', { className: 'quiet' }, 'Below each pair: quality with the new code, and with the old. 100 is a clean picture for the prompt.'),
    el('p', { className: 'quiet' }, sums(r)),
    el('div', { className: 'buttons' },
      el('button', { className: 'plain', onclick: (e) => side(e.target, () => further(cell, more)) }, 'Look further for a broken picture'),
      el('button', { className: 'plain', onclick: (e) => side(e.target, () => rates(cell, more)) }, 'How often is this gate wrong?')),
    more,
  );
}

/* Where the money and the GPU time on this page come from, for one pair. */
function sums(r) {
  const gpu = setup.gpus.find((g) => r.cell.endsWith(`:${g.id}`)), ms = (x) => `${x.toLocaleString('en-US', { maximumFractionDigits: 0 })} ms`;
  return `One picture takes ${ms(r.ms_old)} on the old code and ${ms(r.ms_new)} on the new. At ${setup.images_per_day[r.cell].toLocaleString('en-US')} pictures a day `
    + `and $${gpu.usd_hour.toFixed(2)} an hour the change saves ${money(r.saved)} a day here. Gate cost so far: ${r.n} seeds, old and new, ${minutes(r.runner_ms)} of GPU time. Times, prices and traffic are invented.`;
}

async function side(button, job) {
  button.disabled = true;
  $('error').hidden = true;
  try { await job(); } catch (err) { $('error').textContent = err.message; $('error').hidden = false; $('error').scrollIntoView({ block: 'center' }); }
  button.disabled = false;
}

async function further(cell, box) {
  box.replaceChildren(el('p', {}, 'Looking through 600 seeds…'));
  const got = await call('/api/look-further', { ...gate(), cell });
  if (got.seed === null) {
    box.replaceChildren(el('p', {}, `None of ${got.looked_at} seeds breaks on this pair.${run.rows.find((r) => r.cell === cell)?.reason === 'range' ? ' It is blocked because it comes close to the end of the number range, not for a break we have seen.' : ''}`));
    return;
  }
  const data = await call('/api/pictures', { ...gate(), cell, first_seed: got.seed });
  box.replaceChildren(el('p', {}, el('b', {}, `Seed ${got.seed} is black, twice in a row. `),
    got.seed >= 8 ? `None of the ${got.seed} seeds before it does that, so a check on a few fixed seeds would miss it.` : 'It is one of the first eight.'), strip(data));
}

async function rates(cell, box) {
  box.replaceChildren(el('p', {}, 'Replaying the gate…'));
  const got = await call('/api/error-rates', { ...gate(), cell });
  const pc = (x) => (x > 0 && x < 0.01 ? 'under 1%' : `${Math.round(x * 100)}%`);
  box.replaceChildren(
    el('p', {}, `3,000 pretend pull requests for each line, drawn from the real spread of this pair (${got.spread.toFixed(1)} points). The true loss is known, so the errors can be counted.`),
    el('div', { className: 'scroll' }, el('table', { className: 'list' },
      el('thead', {}, el('tr', {}, ['True loss', 'Passes', 'Blocked', 'Left to a person', 'Seeds used'].map((h) => el('th', {}, h)))),
      el('tbody', {}, got.rates.map((r) => el('tr', {},
        el('td', {}, `${+r.true_loss.toFixed(2)} points${r.true_loss === state.allowed_loss ? ' (the limit)' : ''}`),
        el('td', { className: r.true_loss > state.allowed_loss && r.pass > 0 ? 't-block' : '' }, pc(r.pass)),
        el('td', { className: r.true_loss <= state.allowed_loss && r.block > 0 ? 't-block' : '' }, pc(r.block)),
        el('td', {}, pc(r.person)), el('td', {}, Math.round(r.seeds))))))));
}

function clearPlan() {
  $('plans').hidden = $('confirmed').hidden = true;
}

function findCause() {
  return work('Undoing one part at a time on the stuck pairs…', async (current) => {
    const got = await call('/api/cause', { ...gate(), upkeep: state.upkeep });
    if (!current()) return;
    showPlans(got);
    $('plans').scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
}

function showPlans(got) {
  const upkeep = el('input', { type: 'number', min: 0, max: 10000, step: 5, value: state.upkeep, id: 'upkeep' });
  upkeep.addEventListener('change', () => {
    const v = Number(upkeep.value);
    if (upkeep.value === '' || !(v >= 0 && v <= 10000)) { upkeep.value = state.upkeep; return; }
    state.upkeep = v;
    save();
    findCause();
  });
  const trial = (t) => el('div', {}, `without ${names(t.without)}: `, el('span', { className: `t-${t.state}` }, t.state === 'pass' ? 'passes' : t.why), ` (${t.n} seeds)`);
  const ms = got.pairs.flatMap((p) => p.trials).reduce((s, t) => s + t.runner_ms, 0);
  $('plans').replaceChildren(
    el('h2', {}, 'What did it, and what can still ship'),
    el('p', { className: 'quiet' }, `First suspect named by ${got.suspects_by}. The gate then ran again without it, so a wrong suspect only costs time. These reruns took ${minutes(ms)} of GPU time.`),
    el('div', { className: 'scroll' }, el('table', { className: 'list' },
      el('thead', {}, el('tr', {}, el('th', {}, 'Stuck pair'), el('th', {}, 'Rerun'), el('th', {}, 'Must stay off'))),
      el('tbody', {}, got.pairs.map((p) => el('tr', {}, el('td', {}, pairName(p.cell)), el('td', {}, p.trials.map(trial)), el('td', {}, el('b', {}, names(p.drop)))))))),
    el('h3', {}, 'Two ways to ship'),
    el('p', {}, el('label', { className: 'num' }, 'Keeping one exception alive costs $', upkeep, ' a day')),
    el('div', { className: 'choices' }, got.plans.map((p, i) => {
      const held = Object.keys(p.holds).length, own = p.id === 'exceptions';
      return el('div', { className: `choice${i ? '' : ' best'}` },
        el('b', {}, own ? `Ship it with ${plural(held, 'exception')}` : `Cut the ${names(got.cut)} for all`),
        el('p', {}, own ? 'Stuck pairs keep the old code for the part that hurt them. The rest get the whole change.' : 'One code path for every pair, and less of the change left.'),
        el('p', {}, `Saves ${money(p.saved)} a day${own ? `, less ${money(p.upkeep)} upkeep = ${money(p.net)}` : ''}.${i ? '' : ' The better one at this upkeep.'}`),
        el('button', { className: `plan-button ${i ? 'plain' : 'main'}`, onclick: () => confirmPlan(p.holds, own ? '' : `without the ${names(got.cut)}`) }, own ? 'Confirm with exceptions' : 'Confirm the cut'));
    })),
  );
  $('plans').hidden = false;
}

function confirmPlan(holds, cut, left = {}) {
  return work('Judging the changed pairs again on new seeds…', async (current) => {
    const got = await call('/api/confirm', { ...gate(), holds: { ...holds, ...left } });
    if (!current()) return;
    const fresh = got.rows.filter((r) => r.fresh), bad = got.rows.filter((r) => r.state !== 'pass');
    const gone = Object.keys(left).length;
    const saved = got.rows.reduce((s, r) => s + r.saved, 0);
    const copy = el('button', { className: 'plain', onclick: async () => {
      try { await navigator.clipboard.writeText(got.rollout); copy.textContent = 'Copied'; } catch { copy.textContent = 'Select the text and copy it'; }
    } }, 'Copy the flags file');
    $('confirmed').replaceChildren(...[
      el('p', { className: `line t-${got.overall}` }, bad.length ? `Not confirmed: ${plural(bad.length, 'pair')} did not pass on new seeds`
        : cut ? `Merge ${cut}${gone ? `, with the old code on ${plural(gone, 'pair')}` : ''}` : `Merge with ${plural(Object.keys({ ...holds, ...left }).length, 'exception')}`),
      el('p', {}, `The plan changes ${plural(fresh.length, 'pair')}. ${fresh.length === 1 ? 'It was' : 'They were'} judged again on seeds from 1000 up, which had no part in choosing the plan. `
        + (bad.length ? '' : `All ${got.rows.length} pairs pass, and the change saves ${money(saved)} a day.`)),
      bad.length ? el('ul', {}, bad.map((r) => el('li', {}, `${pairName(r.cell)}: ${r.why}`))) : null,
      bad.length ? el('div', {}, el('p', {}, `The other ${got.rows.length - bad.length} pairs pass. You can ship to them now and leave the old code on ${bad.length === 1 ? 'this one' : 'these'}.`),
        el('button', { className: 'main plan-button', onclick: () => confirmPlan(holds, cut,
          { ...left, ...Object.fromEntries(bad.map((r) => [r.cell, Object.keys(PART)])) }) }, 'Leave the old code there and confirm')) : null,
      got.rollout ? el('div', {}, el('h3', {}, 'Flags file for the merge'), el('pre', {}, got.rollout), copy) : null,
    ].filter(Boolean));
    $('confirmed').hidden = false;
    $('confirmed').scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
}

async function judgeOwn() {
  const allowed = Number($('own-allowed').value);
  if ($('own-allowed').value === '' || !(allowed >= 0 && allowed <= 1000)) {
    $('own-result').replaceChildren(el('p', { className: 't-block' }, 'Allowed loss must be a number from 0 to 1000.'));
    return;
  }
  $('judge').disabled = true;
  try {
    if ($('csv').value.length > 1e6) throw new Error('That is more than 1 MB of text. Send fewer pairs at a time.');
    const got = await call('/api/judge', { csv: $('csv').value, allowed_loss: allowed });
    const need = JSON.parse(got.matrix).include.length;
    $('own-result').replaceChildren(...[
      el('p', { className: `line t-${got.overall}` }, { pass: 'Merge', block: 'Do not merge', more: 'Not decided yet' }[got.overall]),
      el('div', { className: 'scroll' }, el('table', { className: 'list' },
        el('thead', {}, el('tr', {}, ['Pair', 'Verdict', 'Why', 'Seeds'].map((h) => el('th', {}, h)))),
        el('tbody', {}, got.rows.map((r) => el('tr', {}, el('td', {}, r.pair), el('td', { className: `t-${r.state}` }, r.reason === 'limit' ? 'Too close to call' : WORD[r.state]), el('td', {}, r.why), el('td', {}, r.n)))))),
      need ? el('div', {}, el('h3', {}, 'Matrix for the next CI round'), el('p', { className: 'quiet' }, 'Feed it to strategy.matrix in GitHub Actions. Only open pairs are in it.'), el('pre', {}, got.matrix)) : null,
    ].filter(Boolean));
  } catch (err) {
    $('own-result').replaceChildren(el('p', { className: 't-block' }, err.message));
  }
  $('judge').disabled = false;
}

function changed() {
  const allowed = Number($('allowed').value);
  if ($('allowed').value === '' || !(allowed >= 0.5 && allowed <= 20)) {
    $('error').textContent = 'Allowed quality loss must be a number from 0.5 to 20.';
    $('error').hidden = false;
    return;
  }
  state.change = { attention: $('attention').checked, cache: $('cache-on').checked ? Number($('cache').value) : 0, decode: $('decode').checked };
  state.allowed_loss = allowed;
  inputs();
  start();
}

function resetAll() {
  state = structuredClone(SAMPLE);
  inputs();
  $('csv').value = setup.sample;
  $('own-allowed').value = 3;
  $('own-result').replaceChildren();
  start();
}

async function boot() {
  await work('Loading…', async () => {
    setup = await call('/api/setup');
    state = load();
    $('pair-count').textContent = setup.cells.length;
    $('csv').value = setup.sample;
    inputs();
    if (!(await measure(() => true))) return;
    await detail();
  });
}

for (const id of ['attention', 'cache-on', 'cache', 'decode', 'allowed']) $(id).addEventListener('change', () => setup && changed());
$('main-action').addEventListener('click', () => (!run ? boot() : open().length ? untilDecided() : findCause()));
$('one-round').addEventListener('click', oneRound);
$('reset').addEventListener('click', () => (setup ? resetAll() : boot()));
$('judge').addEventListener('click', judgeOwn);
$('own-sample').addEventListener('click', () => { if (setup) { $('csv').value = setup.sample; $('own-result').replaceChildren(); } });
boot();
