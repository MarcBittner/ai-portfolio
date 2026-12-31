import {
  DISCOVERED, EVENT_NAMES, PALETTE, STEP_NAMES, SUBSCRIBERS, broken, draft, handover, nextFix, run, toTypeScript,

} from './engine.js';

const $ =                                      (id        )    => document.getElementById(id)     ;

function el(tag        , props                         = {}, ...kids                   )              {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) node.setAttribute(k, v);
  node.append(...kids);
  return node;
}

let event          = 'install';
let net          = { ...DISCOVERED };
let design         = draft(event);
let results                  = null;
let applied = '';

const EQUIPMENT                           = [
  ['Customer premises', () => 'Fiber terminals, wireless receivers, DSL modems'],
  ['Access', () => `Fiber OLT (API), wireless controller (API${net.wirelessSlow ? ', slow' : ''}), DSLAM (${net.dslamHasApi ? 'API' : 'command line only'})`],
  ['Transport', () => 'Two fiber rings and microwave backhaul to three towers'],
  ['Core', () => 'Edge router with RADIUS for sign-on and speed profiles'],
  ['Operations and billing', () => `Port inventory, ${net.billingHasApi ? 'billing with an API' : 'billing fed by a nightly file'}`],
];

function move(i        , by        )       {
  const steps = [...design.steps];
  const [s] = steps.splice(i, 1);
  steps.splice(i + by, 0, s          );
  change({ ...design, steps });
}

function change(next        , note = '')       {
  design = next;
  applied = note;
  if (results) results = run(event, design, net);
  render();
}

function stepButton(label        , text        , act            , off = false)              {
  const b = el('button', { type: 'button', class: 'small', 'aria-label': label }, text)                     ;
  b.disabled = off;
  b.onclick = act;
  return b;
}

function render()       {
  $('layers').replaceChildren(...EQUIPMENT.map(([name, what]) => el('li', {}, el('b', {}, name), ' ', what())));
  for (const id of Object.keys(EVENT_NAMES)             ) $(`ev-${id}`).setAttribute('aria-pressed', String(id === event));
  $('steps').replaceChildren(...design.steps.map((s, i) => el('li', {},
    el('span', {}, `${i + 1}. ${STEP_NAMES[s]}`),
    el('span', { class: 'ctl' },
      stepButton(`Move up: ${STEP_NAMES[s]}`, '↑', () => move(i, -1), i === 0),
      stepButton(`Move down: ${STEP_NAMES[s]}`, '↓', () => move(i, 1), i === design.steps.length - 1),
      stepButton(`Remove: ${STEP_NAMES[s]}`, '✕', () => change({ ...design, steps: design.steps.filter((x) => x !== s) })),
    ))));
  const spare = PALETTE[event].filter((s) => !design.steps.includes(s));
  $('spare').replaceChildren(...spare.map((s) => stepButton(`Add: ${STEP_NAMES[s]}`, `+ ${STEP_NAMES[s]}`, () => change({ ...design, steps: [...design.steps, s] }))));
  $                  ('retry').checked = design.retry;
  $                  ('rollback').checked = design.rollback;
  $                   ('dsl').value = design.dsl;
  $('code').textContent = toTypeScript(event, design);
  $('doc').textContent = handover(event, design, net);
  renderResults();
}

function renderResults()       {
  const score = $('score');
  if (!results) {
    score.textContent = 'Not run yet.';
    score.className = '';
    $('rows').replaceChildren();
    $('fixbox').hidden = true;
    return;
  }
  const n = broken(results);
  const waiting = results.filter((r) => r.verdict === 'waiting').length;
  score.textContent = `${n} of ${SUBSCRIBERS.length} subscribers left broken${waiting ? `, ${waiting} waiting for a technician` : ''}`;
  score.className = n ? 'bad' : 'good';
  $('rows').replaceChildren(...results.map((r) => el('details', { class: r.verdict },
    el('summary', {}, el('b', {}, r.sub.id), ` ${r.sub.access}: ${r.problem}`),
    el('ol', {}, ...r.log.map((l) => el('li', { class: l.ok ? '' : 'bad' }, `${STEP_NAMES[l.step]}: ${l.note}`))),
  )));
  const fix = nextFix(event, design, net);
  $('fixbox').hidden = !fix && !applied;
  $('fixbtn').hidden = !fix;
  $('fixtext').textContent = [applied && `Applied: ${applied}.`, fix ? `Next: ${fix.label}. ${fix.why}` : 'No further change suggested.'].filter(Boolean).join(' ');
}

const TOUR                     = [
  ['network', 'Start with what discovery found. Switch a fact and the design has to cope with it.'],
  ['workflow', 'This is the workflow as first described on a call. Move, add or remove steps.'],
  ['dryrun', 'Press “Run on 10 subscribers”. Open a row to see each step it went through.'],
  ['dryrun', 'Press “Apply this fix” until nobody is left broken. Watch the count.'],
  ['hand', 'The requirements for engineering are written from your design. Copy them.'],
];
let at = -1;

function tour(i        )       {
  at = i;
  document.querySelectorAll('.lit').forEach((n) => n.classList.remove('lit'));
  const step = TOUR[i];
  $('tour').hidden = !step;
  if (!step) return;
  $('tourtext').textContent = `${i + 1} of ${TOUR.length}. ${step[1]}`;
  $('tournext').textContent = i === TOUR.length - 1 ? 'Done' : 'Next';
  $(step[0]).classList.add('lit');
  $(step[0]).scrollIntoView({ block: 'start', behavior: 'smooth' });
}

for (const id of Object.keys(EVENT_NAMES)             ) {
  $(`ev-${id}`).onclick = () => {
    event = id;
    design = draft(id);
    results = null;
    applied = '';
    render();
  };
}
for (const key of ['dslamHasApi', 'billingHasApi', 'wirelessSlow']         ) {
  const box = $                  (key);
  box.checked = net[key];
  box.onchange = () => {
    net = { ...net, [key]: box.checked };
    change(design);
  };
}
$('retry').onchange = () => change({ ...design, retry: $                  ('retry').checked });
$('rollback').onchange = () => change({ ...design, rollback: $                  ('rollback').checked });
$('dsl').onchange = () => change({ ...design, dsl: $                   ('dsl').value            });
$('run').onclick = () => {
  results = run(event, design, net);
  applied = '';
  render();
};
$('fixbtn').onclick = () => {
  const fix = nextFix(event, design, net);
  if (fix) change(fix.design, fix.label);
};
$('copy').onclick = () => {
  navigator.clipboard.writeText($('doc').textContent ?? '').then(
    () => ($('copy').textContent = 'Copied'),
    () => ($('copy').textContent = 'Select the text above and copy it'),
  );
};
$('tourstart').onclick = () => tour(0);
$('tournext').onclick = () => tour(at + 1);
$('tourend').onclick = () => tour(-1);
render();
