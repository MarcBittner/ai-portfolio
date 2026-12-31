import {
  DISCOVERED, EVENT_NAMES, PALETTE, STEP_NAMES, SUBSCRIBERS, broken, draft, handover, nextFix, run, toTypeScript,
  type Design, type DslMode, type EventId, type Network, type Result, type StepId,
} from './engine.js';

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;

function el(tag: string, props: Record<string, string> = {}, ...kids: (Node | string)[]): HTMLElement {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) node.setAttribute(k, v);
  node.append(...kids);
  return node;
}

let event: EventId = 'install';
let net: Network = { ...DISCOVERED };
let design: Design = draft(event);
let results: Result[] | null = null;
let applied = '';

const EQUIPMENT: [string, () => string][] = [
  ['Customer premises', () => 'Fiber terminals, wireless receivers, DSL modems'],
  ['Access', () => `Fiber OLT (API), wireless controller (API${net.wirelessSlow ? ', slow' : ''}), DSLAM (${net.dslamHasApi ? 'API' : 'command line only'})`],
  ['Transport', () => 'Two fiber rings and microwave backhaul to three towers'],
  ['Core', () => 'Edge router with RADIUS for sign-on and speed profiles'],
  ['Operations and billing', () => `Port inventory, ${net.billingHasApi ? 'billing with an API' : 'billing fed by a nightly file'}`],
];

function move(i: number, by: number): void {
  const steps = [...design.steps];
  const [s] = steps.splice(i, 1);
  steps.splice(i + by, 0, s as StepId);
  change({ ...design, steps });
}

function change(next: Design, note = ''): void {
  design = next;
  applied = note;
  if (results) results = run(event, design, net);
  render();
}

function stepButton(label: string, text: string, act: () => void, off = false): HTMLElement {
  const b = el('button', { type: 'button', class: 'small', 'aria-label': label }, text) as HTMLButtonElement;
  b.disabled = off;
  b.onclick = act;
  return b;
}

function render(): void {
  $('layers').replaceChildren(...EQUIPMENT.map(([name, what]) => el('li', {}, el('b', {}, name), ' ', what())));
  for (const id of Object.keys(EVENT_NAMES) as EventId[]) $(`ev-${id}`).setAttribute('aria-pressed', String(id === event));
  $('steps').replaceChildren(...design.steps.map((s, i) => el('li', {},
    el('span', {}, `${i + 1}. ${STEP_NAMES[s]}`),
    el('span', { class: 'ctl' },
      stepButton(`Move up: ${STEP_NAMES[s]}`, '↑', () => move(i, -1), i === 0),
      stepButton(`Move down: ${STEP_NAMES[s]}`, '↓', () => move(i, 1), i === design.steps.length - 1),
      stepButton(`Remove: ${STEP_NAMES[s]}`, '✕', () => change({ ...design, steps: design.steps.filter((x) => x !== s) })),
    ))));
  const spare = PALETTE[event].filter((s) => !design.steps.includes(s));
  $('spare').replaceChildren(...spare.map((s) => stepButton(`Add: ${STEP_NAMES[s]}`, `+ ${STEP_NAMES[s]}`, () => change({ ...design, steps: [...design.steps, s] }))));
  $<HTMLInputElement>('retry').checked = design.retry;
  $<HTMLInputElement>('rollback').checked = design.rollback;
  $<HTMLSelectElement>('dsl').value = design.dsl;
  $('code').textContent = toTypeScript(event, design);
  $('doc').textContent = handover(event, design, net);
  renderResults();
}

function renderResults(): void {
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

const TOUR: [string, string][] = [
  ['network', 'Start with what discovery found. Switch a fact and the design has to cope with it.'],
  ['workflow', 'This is the workflow as first described on a call. Move, add or remove steps.'],
  ['dryrun', 'Press “Run on 10 subscribers”. Open a row to see each step it went through.'],
  ['dryrun', 'Press “Apply this fix” until nobody is left broken. Watch the count.'],
  ['hand', 'The requirements for engineering are written from your design. Copy them.'],
];
let at = -1;

function tour(i: number): void {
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

for (const id of Object.keys(EVENT_NAMES) as EventId[]) {
  $(`ev-${id}`).onclick = () => {
    event = id;
    design = draft(id);
    results = null;
    applied = '';
    render();
  };
}
for (const key of ['dslamHasApi', 'billingHasApi', 'wirelessSlow'] as const) {
  const box = $<HTMLInputElement>(key);
  box.checked = net[key];
  box.onchange = () => {
    net = { ...net, [key]: box.checked };
    change(design);
  };
}
$('retry').onchange = () => change({ ...design, retry: $<HTMLInputElement>('retry').checked });
$('rollback').onchange = () => change({ ...design, rollback: $<HTMLInputElement>('rollback').checked });
$('dsl').onchange = () => change({ ...design, dsl: $<HTMLSelectElement>('dsl').value as DslMode });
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
