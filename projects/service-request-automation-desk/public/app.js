'use strict';
const $ = (selector) => document.querySelector(selector);
const form = $('#request');
let data;

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  Object.assign(node, attrs);
  return node;
}

function row(cells, tag = 'td') {
  const tr = el('tr');
  for (const cell of cells) {
    const td = el(tag);
    if (cell instanceof Node) td.append(cell); else td.textContent = cell;
    tr.append(td);
  }
  return tr;
}

async function api(url, body) {
  $('#error').hidden = true;
  document.querySelectorAll('button').forEach((b) => { b.disabled = true; });
  try {
    const response = await fetch(url, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : {});
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error);
    data = payload;
    render();
    return true;
  } catch (error) {
    $('#error').textContent = error.message;
    $('#error').hidden = false;
    $('#error').scrollIntoView({ block: 'nearest' });
    return false;
  } finally {
    document.querySelectorAll('button').forEach((b) => { b.disabled = false; });
  }
}

function renderBacklog() {
  const table = $('#backlog');
  table.replaceChildren(row(['Rank', 'Ticket type', 'Score', 'Tickets a month', 'Minutes each', 'Hours a month', 'Reopened', 'Build days', 'Staff votes'], 'th'));
  data.backlog.forEach((item, index) => {
    const votes = el('span', `${item.votes} `);
    const button = el('button', 'Vote', { type: 'button' });
    button.addEventListener('click', () => api(`/api/backlog/${item.id}/vote`, {}));
    votes.append(button);
    const tr = row([index + 1, item.built ? `${item.name} (built below)` : item.name, item.score, item.ticketsPerMonth, item.minutesEach, item.hoursPerMonth, `${item.reopenedPct}%`, item.effortDays, votes]);
    if (item.built) tr.className = 'built';
    table.append(tr);
  });
  const { completed, minutesAvoided } = data.results;
  $('#results').textContent = `Measured since reset: ${completed} request${completed === 1 ? '' : 's'} closed by the flow, ${minutesAvoided} minutes of desk work avoided.`;
}

function fillRoles() {
  const system = data.systems.find((s) => s.id === form.system.value);
  form.role.replaceChildren(...system.roles.map((r) => el('option', r, { value: r })));
}

function renderRuns() {
  const runs = $('#runs');
  if (!data.requests.length) {
    runs.replaceChildren(el('p', 'No requests yet. Submit one above.'));
    return;
  }
  runs.replaceChildren(...data.requests.map((r) => {
    const card = el('article');
    const title = el('h3', `${r.number}: ${r.role} on ${r.systemName} for ${r.staffId} `);
    const kind = r.state === 'Closed complete' ? ' ok' : r.state === 'Needs attention' ? ' bad' : '';
    title.append(el('span', r.state, { className: `state${kind}` }));
    card.append(title);
    card.append(el('p', `Approvals: ${r.approvals.map((a) => `${a.who} ${a.approved ? 'approved' : 'waiting'}`).join(', ')}`));
    const next = r.approvals.find((a) => !a.approved);
    if (next) {
      const button = el('button', `Approve as ${next.who}`, { type: 'button', className: 'primary' });
      button.addEventListener('click', () => api(`/api/requests/${r.number}/approve`, { who: next.who }));
      card.append(button);
    }
    if (r.failure) {
      card.append(el('p', r.failure, { className: 'failure' }));
      const button = el('button', 'Replay after service is restored', { type: 'button', className: 'primary' });
      button.addEventListener('click', () => api(`/api/requests/${r.number}/replay`, {}));
      card.append(button);
    }
    if (r.calls.length) {
      const table = el('table');
      table.append(row(['Try', 'Call', 'HTTP', 'Result', 'Idempotency key'], 'th'));
      for (const c of r.calls) table.append(row([c.attempt, `${c.method} ${c.url}`, c.status, c.result, c.key]));
      const scroll = el('div', null, { className: 'scroll' });
      scroll.append(table);
      card.append(scroll, el('p', `Accounts created in the identity service for this request: ${r.accounts}`, { className: 'result' }));
    }
    return card;
  }));
}

function render() {
  if (!form.system.options.length) {
    form.system.replaceChildren(...data.systems.map((s) => el('option', s.name, { value: s.id })));
    fillRoles();
  }
  renderBacklog();
  renderRuns();
}

form.system.addEventListener('change', fillRoles);
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (await api('/api/requests', Object.fromEntries(new FormData(form)))) $('#runs').scrollIntoView({ behavior: 'smooth' });
});
$('#reset').addEventListener('click', () => api('/api/reset', {}));
api('/api/state');
