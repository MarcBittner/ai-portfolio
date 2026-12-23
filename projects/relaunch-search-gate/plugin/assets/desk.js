const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const num = (n) => n.toLocaleString('en-US');

function say(text, kind = '') {
  $('status').textContent = text;
  $('status').className = kind;
}

async function call(path, body) {
  const res = await fetch('/?rest_route=/gate/v1/' + path, body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message || 'The server did not answer. Try again.');
  return data;
}

function counts(report) {
  const bad = report.rows.filter((r) => r.faults.length);
  return {
    pages: bad.length,
    faults: report.rows.reduce((n, r) => n + r.faults.length, 0) + report.blocked_answer_bots.length,
    visits: bad.reduce((n, r) => n + r.visits, 0),
    ai: bad.reduce((n, r) => n + r.ai, 0),
  };
}

function render(state) {
  const { report, bots } = state;
  $('summary').hidden = !report;
  if (report) {
    const c = counts(report);
    $('summary').innerHTML = [
      [c.faults, 'faults still open'],
      [`${c.pages} of ${report.rows.length}`, 'old addresses at risk'],
      [num(c.visits), 'monthly search visits on them'],
      [num(c.ai), 'monthly visits from AI answers on them'],
    ].map(([v, l]) => `<div class="card"><b>${v}</b>${l}</div>`).join('');
    const rows = [...report.rows].sort((a, b) => (b.faults.length > 0) - (a.faults.length > 0) || b.visits - a.visits);
    $('urls').innerHTML = `<table><thead><tr><th>Old address</th><th>Visits a month</th><th>Server answers</th><th>What is wrong</th></tr></thead><tbody>${rows.map((r) => `
      <tr><td><a href="${esc(r.old)}">${esc(r.old)}</a>${r.old === r.new ? '' : `<br><small>moved to <a href="${esc(r.new)}">${esc(r.new)}</a></small>`}</td>
      <td>${num(r.visits)} <small>search, ${num(r.ai)} AI</small></td>
      <td>${esc(r.status)}</td>
      <td>${r.faults.length ? `<ul>${r.faults.map((f) => `<li><span class="no">${esc(f.text)}</span><button data-url="${esc(r.old)}" data-code="${f.code}">${esc(f.fix)}</button></li>`).join('')}</ul>` : '<span class="ok">Ready</span>'}</td></tr>`).join('')}</tbody></table>`;
    $('robots').textContent = report.robots;
  } else {
    $('urls').innerHTML = '<p class="empty">Nothing checked yet.</p>';
    $('robots').textContent = 'Run the crawl first.';
  }
  $('bots').innerHTML = `<table><thead><tr><th>Crawler</th><th>Used for</th><th>Requests</th><th>Refused</th><th>Last read a page</th><th>robots.txt on new site</th></tr></thead><tbody>${bots.map((b) => `
    <tr><td>${b.bot}</td><td>${b.purpose}</td><td>${num(b.requests)}</td><td class="${b.refused ? 'no' : ''}">${num(b.refused)}</td>
    <td>${b.days_since_read ? b.days_since_read + ' days ago' : 'today'}</td>
    <td><span class="${b.allowed ? 'ok' : b.purpose === 'training' ? '' : 'no'}">${b.allowed ? 'Allowed' : 'Blocked'}</span>
    <button data-bot="${b.bot}" data-allowed="${b.allowed ? '' : '1'}">${b.allowed ? 'Block' : 'Allow'} ${b.bot}</button></td></tr>`).join('')}</tbody></table>`;
}

async function run(path, body, done) {
  document.querySelectorAll('button').forEach((b) => { b.disabled = true; });
  say('Working…');
  try {
    const state = await call(path, body);
    render(state);
    done(state);
  } catch (e) {
    say(e.message, 'bad');
    await call('state').then(render).catch(() => {});
  }
  document.querySelectorAll('button').forEach((b) => { b.disabled = false; });
}

function verdict(state) {
  if (state.launched) return say('Launch approved. Every old address arrives safely and answer engines can read the site.', 'good');
  if (!state.report) return say('');
  const c = counts(state.report);
  const bots = state.report.blocked_answer_bots;
  if (!c.faults) return say('No faults left. The launch can be approved.', 'good');
  say(`Not ready: ${c.faults} faults${bots.length ? `. robots.txt blocks ${bots.join(' and ')}` : ''}.`, 'bad');
}

$('audit').onclick = () => run('audit', {}, verdict);
$('launch').onclick = () => run('launch', {}, verdict);
$('reset').onclick = () => run('reset', {}, () => say('Sample site restored.'));
document.querySelector('main').onclick = (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.code) run('fix', { url: b.dataset.url, code: b.dataset.code }, verdict);
  if (b.dataset.bot) run('bot', { bot: b.dataset.bot, allowed: b.dataset.allowed === '1' }, verdict);
};

call('state').then((s) => { render(s); verdict(s); }).catch((e) => say(e.message, 'bad'));
