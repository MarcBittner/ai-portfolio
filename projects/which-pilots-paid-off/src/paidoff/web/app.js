'use strict';
const $ = (id) => document.getElementById(id);
let chosen = [], was = [], shown = false, data = null, asked = 0;

const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};
const millions = (x) => `${Math.round(x / 1e5) < 0 ? '−' : ''}$${(Math.abs(x) / 1e6).toFixed(1)} million`;

async function load() {
  const turn = ++asked;
  const query = new URLSearchParams({ was: was.join(',') });
  if (data || new URLSearchParams(location.search).has('three')) query.set('three', chosen.join(','));
  const answer = await fetch(`/api/view?${query}`);
  if (turn !== asked) return;
  if (!answer.ok) { location.replace('/'); return; }
  data = await answer.json();
  chosen = data.chosen;
  if (!$('chosen').children.length) build();
  paint();
}

function build() {
  const rows = [...data.ideas].sort((a, b) => chosen.includes(b.id) - chosen.includes(a.id) || b.promised - a.promised);
  rows.forEach((idea, n) => {
    const item = el('li');
    item.id = `row-${idea.id}`;
    const label = el('label');
    const box = el('input');
    box.type = 'checkbox';
    box.value = idea.id;
    box.addEventListener('change', () => tick(idea.id, box.checked));
    const name = el('span', 'name', idea.name);
    const small = el('span', 'small', `${idea.division} · promised ${millions(idea.promised)} a year`);
    const words = el('span', 'words');
    words.append(name, small);
    label.append(box, words);
    item.append(label, el('div', 'proof'));
    $(n < 3 ? 'chosen' : 'others').append(item);
  });
  $('show').disabled = false;
}

const spread = (low, high) => (low === high ? '' : ` (${low} to ${high})`);

function bars(idea, top) {
  const at = (x) => `${(Math.max(0, x) / top) * 100}%`;
  const box = el('div', 'bars');
  const pale = el('div', 'bar pale');
  pale.style.width = at(idea.promised);
  box.append(pale);
  const line = el('div', 'line');
  if (idea.can_tell) {
    const dark = el('div', 'bar dark');
    dark.style.width = at(idea.value);
    const range = el('div', 'range');
    range.style.left = at(idea.low);
    range.style.width = `${(Math.max(0, idea.high - Math.max(0, idea.low)) / top) * 100}%`;
    line.append(dark, range);
  }
  box.append(line);
  return box;
}

function proof(idea, top) {
  const out = document.createDocumentFragment();
  out.append(bars(idea, top));
  const value = idea.can_tell
    ? `${idea.figures.value} a year ${idea.value < 0 ? 'after its running cost: a loss' : 'supported'}${spread(idea.figures.low, idea.figures.high)}`
    : 'No figure from this pilot';
  out.append(el('p', 'value', value));
  const verdict = el('p', 'why');
  verdict.append(el('strong', `word ${idea.verdict.split(' ')[0].toLowerCase()}`, idea.verdict), ` ${idea.reason}`);
  out.append(verdict);
  if (idea.hours) out.append(el('p', 'hours', idea.hours));
  const fold = el('details');
  fold.append(el('summary', '', 'Why'));
  const f = idea.figures;
  const facts = [
    ['What it does', `${idea.does} ${idea.note}`.trim()],
    ['Business owner', idea.owner],
    ['Measure agreed before the start', idea.measure],
    ['Baseline at the pilot sites', `${f.base} ${idea.unit}`],
    ['Improvement at the pilot sites', `${f.with} ${idea.unit}`],
    ['Improvement at the comparison sites', `${f.without} ${idea.unit}`],
    ['As measured, in money', idea.can_tell ? `${f.measured} a year${spread(f.measured_low, f.measured_high)}`
      : 'no figure'],
    ['After the correction', idea.can_tell ? `${f.value} a year${spread(f.low, f.high)}` : 'no figure'],
    ['Suggestions in the log', `${f.suggested}, followed ${f.followed}, of which already planned ${f.already}`],
    ['Plans it changed', `${f.changed} of ${f.suggested}`],
    ['Volume', idea.volume],
    ['Worth of a unit', idea.worth],
    ['Agreed by', idea.agreed_by],
  ];
  const list = el('dl');
  facts.forEach(([k, v]) => list.append(el('dt', '', k), el('dd', '', v)));
  const links = el('p', 'links');
  const query = data.chosen.length === 3 ? `?three=${data.chosen.join(',')}` : '';
  [[`/sum/${idea.id}${query}`, 'The sum, step by step'], [`/data/${idea.id}/weeks.csv`, 'Weekly rows (CSV)'],
    [`/data/${idea.id}/log.csv`, 'Log (CSV)']].forEach(([href, text]) => {
    const a = el('a', '', text);
    a.href = href;
    links.append(a);
  });
  fold.append(list, links);
  out.append(fold);
  return out;
}

function paint() {
  const top = Math.max(...data.ideas.map((i) => Math.max(i.promised, i.high || 0)));
  data.ideas.forEach((idea) => {
    const row = $(`row-${idea.id}`);
    const box = row.querySelector('input');
    box.checked = chosen.includes(idea.id);
    box.disabled = !box.checked && chosen.length >= 3;
    row.classList.toggle('ticked', box.checked);
    const target = row.querySelector('.proof');
    const open = target.querySelector('details')?.open;
    target.replaceChildren();
    if (shown) {
      target.append(proof(idea, top));
      if (open) target.querySelector('details').open = true;
    }
  });
  $('limit').hidden = chosen.length < 3;
  $('result').hidden = !shown;
  $('go').hidden = shown;
  $('intro').hidden = shown;
  $('sentence').textContent = data.sentence;
  $('swap').textContent = data.swap;
  $('notes').replaceChildren(...data.notes.map((n) => el('p', '', n)));
  const ready = chosen.length === 3;
  const board = $('board');
  board.textContent = ready ? 'The one page for the board' : 'Tick three to get the board page';
  if (ready) board.href = `/board?three=${chosen.join(',')}`; else board.removeAttribute('href');
}

async function tick(id, on) {
  if (chosen.length === 3) was = [...chosen];
  chosen = on ? [...chosen, id] : chosen.filter((k) => k !== id);
  if (shown) history.replaceState(null, '', `?three=${chosen.join(',')}`);
  await load();
}

function reveal() {
  shown = true;
  history.replaceState(null, '', `?three=${chosen.join(',')}`);
  paint();
  window.scrollTo(0, 0);
}

function reset() {
  location.assign('/');
}

const steps = [
  { text: 'Step 1 of 4. Your three are the three biggest promises. Next shows what their pilots proved.',
    at: () => $('show'), act: async () => { if (!shown) reveal(); } },
  { text: 'Step 2 of 4. The loudest idea is the sales forecast. It is accurate. Next opens why it still stops.',
    at: () => $('row-forecast'), act: async () => { $('row-forecast').querySelector('details').open = true; } },
  { text: 'Step 3 of 4. Change your three. Next takes the order reader in place of the sales forecast.',
    at: () => $('row-orders'),
    act: async () => {
      if (chosen.includes('forecast') && !chosen.includes('orders')) {
        await tick('forecast', false);
        await tick('orders', true);
      }
    } },
  { text: 'Step 4 of 4. The sum on top has moved. The board button opens one page to print.',
    at: () => $('result'), act: async () => {} },
];
let step = -1;

function guide(n) {
  step = n;
  document.querySelectorAll('.here').forEach((node) => node.classList.remove('here'));
  $('guide').hidden = n < 0;
  document.body.classList.toggle('touring', n >= 0);
  if (n < 0) return;
  $('guide-text').textContent = steps[n].text;
  $('guide-next').textContent = n === steps.length - 1 ? 'Close' : 'Next';
  const target = steps[n].at();
  target.classList.add('here');
  target.scrollIntoView({ block: 'center' });
}

$('show').addEventListener('click', reveal);
$('reset').addEventListener('click', reset);
$('tour').addEventListener('click', () => { if (data) guide(0); });
$('guide-next').addEventListener('click', async () => {
  $('guide-next').disabled = true;
  await steps[step].act();
  guide(step === steps.length - 1 ? -1 : step + 1);
  $('guide-next').disabled = false;
});

const linked = new URLSearchParams(location.search).get('three');
shown = linked !== null;
chosen = (linked || '').split(',').filter(Boolean);
load();
