interface StepView { id: string; title: string; needs: string[]; state: string; attempts: number; note: string }
interface Run { id: string; workflowTitle: string; service: string; key: string; state: string; steps: StepView[]; log: string[] }
interface Metrics { runs: number; succeeded: number; awaitingApproval: number; deadLetter: number; rolledBack: number; retries: number; duplicatesIgnored: number }

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

let selected = '';
let goals: Record<string, string> = {};

async function call(path: string, body?: unknown): Promise<any> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.message ?? res.statusText);
  return data;
}

function badge(state: string): string {
  return `<span class="badge ${state}">${state.replace(/-/g, ' ')}</span>`;
}

async function refresh(): Promise<void> {
  const { runs, metrics } = (await call('/api/runs')) as { runs: Run[]; metrics: Metrics };
  $('metrics').innerHTML = ([
    ['Runs', metrics.runs], ['Succeeded', metrics.succeeded], ['Need approval', metrics.awaitingApproval],
    ['Dead letter', metrics.deadLetter], ['Rolled back', metrics.rolledBack], ['Retries', metrics.retries],
    ['Duplicates ignored', metrics.duplicatesIgnored],
  ] as [string, number][]).map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`).join('');
  if (!runs.some((r) => r.id === selected)) selected = runs[0]?.id ?? '';
  $('runs').innerHTML = runs.map((r) =>
    `<tr data-id="${r.id}" class="${r.id === selected ? 'selected' : ''}"><td><button class="link">${r.id}</button></td>` +
    `<td>${esc(r.workflowTitle)}</td><td>${esc(r.service)}</td><td>${badge(r.state)}</td></tr>`).join('');
  show(runs.find((r) => r.id === selected));
}

let shown = '';
function show(run: Run | undefined): void {
  const snapshot = JSON.stringify(run ?? null);
  if (snapshot === shown) return;
  shown = snapshot;
  if (!run) { $('detail').innerHTML = ''; return; }
  const actions = run.state === 'needs-approval'
    ? `<button data-act="approve">Approve</button> <button data-act="reject" class="secondary">Reject</button>`
    : run.state === 'dead-letter' ? `<button data-act="replay">Replay from dead letter</button>` : '';
  $('detail').innerHTML =
    `<h2>${run.id}: ${esc(run.workflowTitle)} on ${esc(run.service)} ${badge(run.state)}</h2>` +
    `<div class="actions">${actions}</div>` +
    `<div class="scroll"><table><thead><tr><th>Step</th><th>State</th><th>Tries</th><th>Result</th></tr></thead><tbody>` +
    run.steps.map((s) => `<tr><td>${esc(s.title)}${s.needs.length ? `<small>after ${s.needs.join(' + ')}</small>` : ''}</td>` +
      `<td>${badge(s.state)}</td><td>${s.attempts}</td><td class="note">${esc(s.note)}</td></tr>`).join('') +
    `</tbody></table></div><h3>Audit log</h3><ol class="log">${run.log.map((l) => `<li>${esc(l)}</li>`).join('')}</ol>`;
}

function error(e: unknown): void {
  $('message').textContent = e instanceof Error ? e.message : String(e);
}

async function start(): Promise<void> {
  const catalog = await call('/api/catalog');
  goals = Object.fromEntries(catalog.workflows.map((w: any) => [w.id, w.goal]));
  const workflow = $<HTMLSelectElement>('workflow');
  workflow.innerHTML = catalog.workflows.map((w: any) => `<option value="${w.id}">${esc(w.title)}</option>`).join('');
  $<HTMLSelectElement>('service').innerHTML = catalog.services.map((s: string) => `<option>${s}</option>`).join('');
  const goal = () => { $('goal').textContent = goals[workflow.value]; };
  workflow.onchange = goal;
  goal();
  const key = $<HTMLInputElement>('key');
  key.value = `req-${Math.floor(Math.random() * 9000 + 1000)}`;

  $<HTMLFormElement>('form').onsubmit = async (ev) => {
    ev.preventDefault();
    try {
      const res = await call('/api/runs', {
        workflow: workflow.value, service: $<HTMLSelectElement>('service').value,
        fault: $<HTMLSelectElement>('fault').value, key: key.value,
      });
      selected = res.run.id;
      $('message').textContent = res.duplicate
        ? `Request key ${key.value} was already used: showing ${res.run.id}, nothing new started.` : '';
      await refresh();
    } catch (e) { error(e); }
  };
  $('runs').onclick = (ev) => {
    const row = (ev.target as HTMLElement).closest('tr');
    if (row?.dataset.id) { selected = row.dataset.id; refresh().catch(error); }
  };
  $('detail').onclick = async (ev) => {
    const act = (ev.target as HTMLElement).dataset.act;
    if (!act) return;
    try { await call(`/api/runs/${selected}/${act}`, {}); $('message').textContent = ''; await refresh(); } catch (e) { error(e); }
  };
  $('reset').onclick = async () => {
    try { await call('/api/reset', {}); selected = ''; $('message').textContent = ''; await refresh(); } catch (e) { error(e); }
  };
  await refresh();
  setInterval(() => refresh().catch(error), 700);
}

start().catch(error);
