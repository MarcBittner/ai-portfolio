'use strict';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const list = (l) => (l.length < 2 ? l.join('') : l.slice(0, -1).join(', ') + ' and ' + l[l.length - 1]);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const PIECE = 512;

const memory = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private window: the copy lasts until the page closes */ } },
};
const workspace = memory.get('workspace') ||
  Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');
memory.set('workspace', workspace);

let desk, all = false, busy = false, editing = null;
const said = {}; // what the last upload of each device answered

class Refusal extends Error {
  constructor(error) { super(error.message); this.code = error.code; this.details = error.details || {}; }
}

async function call(method, path, body, headers = {}) {
  const line = document.createElement('li');
  line.textContent = `${method} ${path}${headers['Upload-Offset'] ? '  Upload-Offset: ' + headers['Upload-Offset'] : ''}`;
  $('wire').prepend(line);
  while ($('wire').children.length > 60) $('wire').lastChild.remove();
  let res;
  try {
    res = await fetch(path, { method, headers: { 'X-Workspace': workspace, ...headers }, body: body && !(body instanceof Uint8Array) ? JSON.stringify(body) : body });
  } catch {
    line.textContent += '  no answer';
    throw new Error('The server does not answer. Nothing is lost: try again.');
  }
  line.textContent += `  ${res.status}`;
  const out = await res.json().catch(() => null);
  if (!res.ok || !out) throw out?.error ? new Refusal(out.error) : new Error(`The server answered ${res.status}. Try again.`);
  return out;
}

function notice(text, bad) {
  $('notice').hidden = !text;
  $('notice').textContent = text || '';
  $('notice').className = bad ? 'bad' : '';
}

async function act(work) {
  if (busy) return;
  busy = true;
  notice('');
  draw();
  try {
    await work();
  } catch (e) {
    notice(e.message, true);
  }
  try {
    desk = await fetchDesk();
  } catch (e) {
    notice(e.message, true);
  }
  busy = false;
  draw();
}

async function load(expected) {
  desk = await fetchDesk(expected);
  draw();
}

async function fetchDesk(expected) {
  const desk = await call('GET', '/api/desk');
  const before = memory.get('started');
  if (before && before !== desk.started && !expected) {
    notice('Your practice copy was cleared, because the server started again or needed the room. This is the sample.');
    for (const k in said) delete said[k];
    editing = null;
  }
  memory.set('started', desk.started);
  return desk;
}

/* ---- sending ---- */

async function send(device, cutAfter) {
  const bytes = new TextEncoder().encode(device.text);
  const body = { device: device.id, base_revision: device.base_revision, size: device.size, sha256: device.sha256 };
  let upload = await call('POST', '/api/uploads', body);
  const show = () => { device.upload = upload; draw(); };
  show();
  for (let sent = 0; !upload.receipt && upload.received < upload.size; sent++) {
    if (sent === cutAfter) {
      said[device.id] = 'cut';
      return;
    }
    await wait(140);
    const at = upload.received;
    try {
      upload = await call('PATCH', `/api/uploads/${upload.id}`, bytes.slice(at, at + PIECE), { 'Upload-Offset': String(at) });
    } catch (e) {
      if (e.code !== 'wrong_offset') throw e;
      upload = { ...upload, received: e.details.received };
    }
    show();
  }
  const receipt = await call('POST', `/api/uploads/${upload.id}/commit`);
  said[device.id] = receipt.repeated ? 'repeated' : 'merged';
}

/* ---- text ---- */

const HEADING = /^\\(?:ms\d?|mr|s\d?|sr|r|d|sp|sd\d?|cl|cp|cd)(?: |$)/;

// USFM becomes words with a class, so that it can be read and compared.
function words(usfm) {
  const out = [];
  const add = (s, cls) => s.split(/\s+/).filter(Boolean).forEach((w) => out.push({ w, cls }));
  for (const line of usfm.split('\n')) {
    if (HEADING.test(line)) { add(line.replace(HEADING, ''), 'head'); continue; }
    if (/^\\v /.test(line)) {
      const [, ref, rest] = line.match(/^\\v (\S+) ?(.*)$/);
      out.push({ w: ref, cls: 'num' });
      inline(rest, add);
    } else {
      const rest = line.replace(/^\\([a-z]+\d*) ?/, '');
      out.push({ w: '¶', cls: 'note' });
      inline(rest, add);
    }
  }
  return out;
}

function inline(s, add) {
  s.split(/(\\f .*?\\f\*|\\x .*?\\x\*)/).forEach((part, i) => {
    const plain = part.replace(/^\\[fx] \S+ /, '').replace(/\\\+?[a-z]+\d*(-[se])?\*?/g, ' ');
    add(i % 2 ? `[Note: ${plain.trim()}]` : plain, i % 2 ? 'note' : '');
  });
}

function changed(a, b) { // marks the words of b that are not in a
  const n = a.length, m = b.length;
  const same = (i, j) => a[i].w === b[j].w && a[i].cls === b[j].cls;
  const t = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) t[i][j] = same(i, j) ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const marks = [];
  let i = 0, j = 0;
  while (j < m) {
    if (i < n && same(i, j)) { marks.push(false); i++; j++; } else if (i < n && t[i + 1][j] >= t[i][j + 1]) i++;
    else { marks.push(true); j++; }
  }
  return marks;
}

function read(usfm, base) {
  const w = words(usfm);
  const old = base ? words(base) : [];
  const marks = base && w.length * old.length < 250000 ? changed(old, w) : w.map(() => false);
  let html = '';
  for (let i = 0; i < w.length;) {
    let j = i;
    while (j < w.length && w[j].cls === w[i].cls && marks[j] === marks[i]) j++;
    let s = esc(w.slice(i, j).map((x) => x.w).join(' '));
    if (marks[i]) s = `<ins>${s}</ins>`;
    html += w[i].cls ? `<span class="${w[i].cls}">${s}</span> ` : `${s} `;
    i = j;
  }
  return html;
}

function cell(text, base, sameWord) {
  if (!text) return '<span class="gone">Not in the file</span>';
  if (text === base) return `<span class="none">${sameWord}</span>`;
  return read(text, base);
}

/* ---- the desk ---- */

const uploaded = (d) => d.upload?.receipt;
const nameOf = (id) => desk.devices.find((d) => d.id === id)?.name || id;

function headline() {
  const g = desk.gate, waiting = desk.devices.filter((d) => !uploaded(d));
  if (waiting.length === desk.devices.length) {
    return [`Two translators worked offline for three weeks. Both rewrote ${list(desk.devices_collide)}.`,
      `This server joins the drafts of a Bible translation team verse by verse, and asks a person only where two wordings collide. If the tablet's file simply replaced the laptop's, work on ${list(desk.lost_if_last_upload_wins)} would be gone, ${list(desk.gone_if_last_upload_wins)} would drop out of the book, and nobody would be told.`];
  }
  if (g.undecided.length) return [`${plural(g.undecided.length, 'passage has', 'passages have')} two wordings. All other changes are merged.`, 'The server kept its own text and set the other wording beside it. A person who knows the language decides.'];
  if (waiting.length) return [`Revision ${desk.revision} is merged. The ${waiting[0].name.toLowerCase()} is still waiting.`, 'Its file also started from revision 12, before the work that just arrived.'];
  if (g.unchecked.length) return [`Every wording is settled. ${plural(g.unchecked.length, 'verse needs', 'verses need')} a new check before print.`, 'A check belongs to the exact wording that was read. When the wording changed, the check fell away.'];
  if (desk.releases[0].revision === desk.revision) return [`Release ${desk.releases[0].number} is ready for typesetting.`, 'It is frozen. Later uploads make new revisions and leave this release alone.'];
  return ['Everything is decided and checked.', `Revision ${desk.revision} can be released.`];
}

function next() {
  const g = desk.gate, waiting = desk.devices.filter((d) => !uploaded(d));
  const cut = waiting.find((d) => d.upload?.received > 0);
  const under = (d) => `under <b>${esc(d.name)}</b>`;
  if (cut) return `Press <b>Resume</b> ${under(cut)}. Only the missing pieces are sent.`;
  if (waiting.length === desk.devices.length) return `Press <b>Send</b> ${under(waiting[0])}. Then try <b>Send on a bad link</b> ${under(waiting[1])}.`;
  if (waiting.length) return `Press <b>Send on a bad link</b> ${under(waiting[0])}, to see what a dropped connection does.`;
  if (g.undecided.length) return `Choose a wording for ${list(g.undecided)}. <button data-go="${esc(g.undecided[0])}">Go to ${esc(g.undecided[0])}</button>`;
  if (g.unchecked.length) return 'Read the new wordings below, then press <b>Mark all verses checked</b>.';
  if (desk.releases[0].revision !== desk.revision) return `Press <b>Release this text</b> under <b>Server and print</b>.`;
  return 'Download the file, or merge texts of your own under <b>Your own files</b>.';
}

function lane(d) {
  const u = d.upload, r = uploaded(d), got = u ? u.received : 0;
  const pieces = Array.from({ length: Math.ceil(d.size / PIECE) }, (_, i) => `<i class="${got >= Math.min(d.size, (i + 1) * PIECE) ? 'in' : ''}"></i>`).join('');
  let news = esc(d.story), buttons;
  const off = busy ? 'disabled' : '';
  if (r) {
    const parts = [
      ['Taken from this file', r.taken], ['Heading from one side, verse from the other', r.combined], ['Same change on both sides', r.same_on_both_sides],
      ['Kept, because the file lacks', r.kept_because_missing], ['Left to a person', r.conflicts],
    ].filter(([, l]) => l.length).map(([what, l]) => `<li>${what}: ${list(l)}</li>`).join('');
    news = (said[d.id] === 'repeated'
      ? '<b>The server knew this file already.</b> Nothing was merged twice. The first receipt again:'
      : `<b>Merged${r.revision > r.revision_before ? ` as revision ${r.revision}` : ', no new text'}.</b>`) + `</p><ul class="receipt">${parts}</ul><p>`;
    buttons = `<button data-send="${d.id}" ${off}>Send again</button>`;
  } else if (got > 0) {
    news = `<b>${busy ? 'Sending' : 'The link dropped'}.</b> ${got} of ${d.size} bytes are on the server. The text is still revision ${desk.revision}.`;
    buttons = `<button class="main" data-send="${d.id}" ${off}>Resume</button>`;
  } else {
    buttons = `<button class="main" data-send="${d.id}" ${off}>Send</button><button data-cut="${d.id}" ${off}>Send on a bad link</button>`;
  }
  return `<div class="lane ${d.id}"><div class="who"><h2>${esc(d.name)}</h2><span>started from revision ${d.base_revision}, ${d.size} bytes</span></div>
    <div class="pieces" role="img" aria-label="${got} of ${d.size} bytes sent">${pieces}</div><p>${news}</p><div class="row">${buttons}</div></div>`;
}

function press() {
  const g = desk.gate, rel = desk.releases[0];
  const items = [
    g.undecided.length && `<li><span class="state stop">Undecided</span> ${list(g.undecided)}</li>`,
    g.unchecked.length && `<li><span class="state wait">Not checked</span> ${list(g.unchecked)}</li>`,
    g.gaps.length && `<li><span class="state stop">No text</span> ${list(g.gaps)}</li>`,
  ].filter(Boolean);
  const current = rel.revision === desk.revision;
  return `<div class="lane press"><div class="who"><h2>Server and print</h2><span>text is revision ${desk.revision}</span></div>
    ${items.length ? `<ul class="blockers">${items.join('')}</ul>` : `<p><span class="state ok">Ready</span> ${current ? `This text is release ${rel.number}.` : 'Every verse is decided and checked.'}</p>`}
    <p class="soft">Last release: number ${rel.number} from revision ${rel.revision}, checksum ${rel.sha256.slice(0, 10)}. <button class="link" data-release="${rel.number}">Download USFM</button></p>
    <div class="row"><button id="release" class="${g.open && !current ? 'main' : ''}" ${busy || !g.open || current ? 'disabled' : ''}>Release this text</button></div></div>`;
}

function decision(c, key, columns) {
  const off = busy ? 'disabled' : '';
  const open = editing?.key === key;
  return `<tr class="decide"><td></td><td colspan="${columns - 1}"><div><p>${esc(c.why)}</p>${open
    ? `<textarea id="wording" aria-label="Your wording for ${esc(c.label)}">${esc(editing.text)}</textarea><div class="row"><button class="main" data-take="text" data-key="${esc(key)}" ${off}>Save this wording</button><button data-cancel ${off}>Cancel</button></div>`
    : `<div class="row"><button data-take="server" data-key="${esc(key)}" ${off}>Keep the server's text</button>${c.reason === 'partial' ? '' : `<button data-take="incoming" data-key="${esc(key)}" ${off}>Take the text from ${esc(c.device ? 'the ' + nameOf(c.device).toLowerCase() : 'the arriving file')}</button>`}<button data-write="${esc(key)}" ${off}>Write it myself</button></div>`}</div></td></tr>`;
}

function deskRow(r) {
  const [a, b] = desk.devices.map((d) => r.devices[d.id]);
  const unchecked = r.verses.filter((v) => !v.checked).map((v) => v.label);
  const fresh = desk.devices.every((d) => !uploaded(d));
  let state;
  if (r.conflicts.length) state = '<span class="state stop">Decide</span>';
  else if (unchecked.length) state = `<span class="state wait">Not checked</span><button data-check="${unchecked.join(' ')}" ${busy ? 'disabled' : ''}>Mark checked</button>`;
  else if (fresh && a !== r.base && b !== r.base && a !== b && a && b) state = `<span class="state">${desk.devices_collide.includes(r.label) ? 'Both reworded it' : 'Heading and verse'}</span>`;
  else if (fresh && (!a || !b)) state = '<span class="state">File ends early</span>';
  else if (fresh && a === b && a !== r.base) state = '<span class="state">Same change</span>';
  else if (fresh && (a !== r.base || b !== r.base)) state = `<span class="state">Changed on the ${a !== r.base ? 'laptop' : 'tablet'}</span>`;
  else state = '<span class="state ok">Checked</span>';
  const clash = r.conflicts.length || (fresh && desk.devices_collide.includes(r.label));
  return `<tr class="${clash ? 'clash' : ''}" data-row="${esc(r.label)}"><td class="ref">${r.label}</td><td class="text" data-of="Revision 12">${read(r.base)}</td>
    ${desk.devices.map((d) => `<td class="text ${d.id}" data-of="${esc(d.name)}">${cell(r.devices[d.id], r.base, 'No change')}</td>`).join('')}
    <td class="text" data-of="Server now">${cell(r.server, r.base, 'As revision 12')}</td><td>${state}</td></tr>` +
    r.conflicts.map((c) => decision(c, 'c' + c.id, 6)).join('');
}

function otherRow(c) { // a title or a heading after the last verse
  return `<tr class="clash" data-row="${esc(c.label)}"><td class="ref">${esc(c.label)}</td><td></td>${desk.devices.map((d) => d.id === c.device ? `<td class="text" data-of="${esc(d.name)}">${read(c.incoming)}</td>` : '<td></td>').join('')}
    <td class="text" data-of="Server now">${read(c.server)}</td><td><span class="state stop">Decide</span></td></tr>` + decision(c, 'c' + c.id, 6);
}

function draw() {
  if (!desk) return;
  if ($('wording') && editing) editing.text = $('wording').value;
  const [title, lead] = headline();
  const rows = all ? desk.rows : desk.rows.filter((r) => r.server !== r.base || r.conflicts.length || Object.values(r.devices).some((t) => t !== r.base));
  const loose = desk.gate.unchecked;
  for (const id of ['reset', 'tab-desk', 'tab-own']) $(id).disabled = busy;
  $('desk').innerHTML = `<h1>${title}</h1><p class="lead">${lead}</p>
    <p class="next"><b>Next:</b> ${next()}</p>
    <div class="lanes">${desk.devices.map(lane).join('')}${press()}</div>
    <div class="bar"><h2>${all ? 'All verses' : 'Changed verses'}</h2>
      ${loose.length && !desk.gate.undecided.length ? `<button id="check-all" ${busy ? 'disabled' : ''}>Mark all verses checked</button>` : ''}
      <button id="all">${all ? 'Show changed verses' : 'Show all verses'}</button></div>
    <div class="scroll" tabindex="0" role="region" aria-label="Verses side by side"><table><thead><tr><th class="c-ref">Verse</th><th>Revision 12<small>where both devices started</small></th>
      ${desk.devices.map((d) => `<th class="${d.id}">${esc(d.name)}<small>changed words are marked</small></th>`).join('')}
      <th>Server now<small>revision ${desk.revision}</small></th><th class="c-state">State</th></tr></thead><tbody>${rows.map(deskRow).join('')}${desk.other_conflicts.map(otherRow).join('')}</tbody></table></div>`;
}

/* ---- your own files ---- */

const own = { base: '', server: '', incoming: '', result: null, decisions: {}, wrong: null };
const FIELDS = [
  ['base', 'The shared start', 'The last version both teams had.'],
  ['server', "The server's text", 'What the server holds now.'],
  ['incoming', 'The arriving file', 'What the device sends.'],
];
const KIND = { server: 'Server kept', incoming: 'Taken from the file', same: 'Same change', combined: 'Both kept', conflict: 'Decide' };

function drawOwn() {
  if ($('wording') && editing) editing.text = $('wording').value;
  const r = own.result;
  let result = '';
  if (r) {
    const open = r.rows.filter((x) => x.kind === 'conflict' && !own.decisions[x.label]).length;
    const loss = [...new Set([...r.lost_if_last_upload_wins, ...r.gone_if_last_upload_wins])];
    result = `<div class="result"><h2 class="big">${open ? `${plural(open, 'passage needs', 'passages need')} a decision.` : 'The files are one text again.'}</h2>
      <p class="lead">${plural(r.unchanged, 'passage is', 'passages are')} the same everywhere. ${loss.length ? `Replacing the server's file with the arriving one would have cost work at ${esc(loss.length > 12 ? loss.slice(0, 12).join(', ') + ` and ${loss.length - 12} more` : list(loss))}.` : ''}</p>
      ${r.rows.length ? `<div class="scroll" tabindex="0" role="region" aria-label="Changed passages"><table><thead><tr><th class="c-ref">Verse</th><th>Shared start</th><th>Server</th><th>Arriving file</th><th class="c-state">Result</th></tr></thead><tbody>${r.rows.map((x) => {
        const d = own.decisions[x.label], open = x.kind === 'conflict' && !d;
        const word = d ? { server: 'Server chosen', incoming: 'File chosen', text: 'Own wording' }[d.take] : KIND[x.kind];
        return `<tr class="${open ? 'clash' : ''}"><td class="ref">${esc(x.label)}</td><td class="text" data-of="Shared start">${x.base ? read(x.base) : '<span class="none">New</span>'}</td>
          <td class="text" data-of="Server">${x.server ? cell(x.server, x.base, 'No change') : '<span class="none">Not there</span>'}</td>
          <td class="text" data-of="Arriving file">${x.missing && x.reason !== 'cut' ? '<span class="gone">Not in the file</span>' : x.incoming ? cell(x.incoming, x.base, 'No change') : '<span class="none">Not there</span>'}</td>
          <td><span class="state ${open ? 'stop' : 'ok'}">${word}</span>${d ? `<button data-undo="${esc(x.label)}">Undo</button>` : ''}</td></tr>` + (open ? decision(x, x.label, 5) : '');
      }).join('')}</tbody></table></div>` : ''}
      <div class="result"><label for="merged"><b>Merged USFM</b></label><textarea id="merged" readonly>${esc(r.merged)}</textarea>
      <button id="save" ${open ? 'disabled' : ''}>${open ? 'Download after the last decision' : 'Download merged USFM'}</button></div></div>`;
  }
  $('own').innerHTML = `<h1>Merge your own USFM</h1><p class="lead">Edit the three versions, paste your own, or open files. The server merges them and keeps nothing.</p>
    <div class="files">${FIELDS.map(([f, name, hint]) => `<div><label for="f-${f}">${name}</label><span class="soft">${hint}</span>
      <textarea id="f-${f}" data-field="${f}" class="${own.wrong === f ? 'wrong' : ''}" spellcheck="false">${esc(own[f])}</textarea>
      <input type="file" data-file="${f}" accept=".usfm,.sfm,.txt" aria-label="Open a file for ${name.toLowerCase()}"></div>`).join('')}</div>
    <div class="row"><button id="merge" class="main" ${busy ? 'disabled' : ''}>Merge</button><button id="example">Load the Ruth example</button></div>${result}`;
}

async function example() {
  own.base = await usfm('/api/revisions/12/usfm');
  [own.server, own.incoming] = desk.devices.map((d) => d.text);
  Object.assign(own, { result: null, decisions: {}, wrong: null });
}

async function mergeOwn(decisions) {
  notice('');
  own.wrong = null;
  // A server that refuses a large body may close the line before the reason arrives.
  if (new Blob([JSON.stringify([own.base, own.server, own.incoming])]).size > 2.9 * (1 << 20)) {
    notice('The three texts together may have up to 2.9 MB. Merge one book at a time.', true);
    return;
  }
  if (busy) return;
  busy = true;
  if ($('merge')) $('merge').disabled = true;
  try {
    own.result = await call('POST', '/api/merge', { base: own.base, server: own.server, incoming: own.incoming, decisions });
    own.decisions = decisions;
    editing = null;
  } catch (e) {
    own.wrong = e.details?.field || null;
    if (own.wrong) own.result = null;
    notice(e.message, true);
  }
  busy = false;
  drawOwn();
}

function download(text, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

async function usfm(path) {
  let res;
  try { res = await fetch(path, { headers: { 'X-Workspace': workspace } }); } catch { throw new Error('The server does not answer. Try again.'); }
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.error?.message || `The server answered ${res.status}. Try again.`);
  return res.text();
}

// The address holds the open screen, so that back and reload stay on it.
async function show() {
  if (!desk) return;
  const toOwn = location.hash === '#own';
  if ($('own').hidden !== toOwn) return;
  notice('');
  editing = null;
  $('desk').hidden = toOwn;
  $('own').hidden = !toOwn;
  $('tab-desk').setAttribute('aria-pressed', !toOwn);
  $('tab-own').setAttribute('aria-pressed', toOwn);
  $(toOwn ? 'desk' : 'own').innerHTML = '';
  if (!toOwn) { draw(); return; }
  if (!own.base) await example().catch((err) => notice(err.message, true));
  drawOwn();
}
addEventListener('hashchange', show);

/* ---- clicks ---- */

document.addEventListener('click', async (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  const d = b.dataset, inOwn = !$('own').hidden;
  const device = (id) => desk.devices.find((x) => x.id === id);
  if (d.send) act(() => send(device(d.send)));
  else if (d.cut) act(() => send(device(d.cut), 3));
  else if (d.check) act(() => call('POST', '/api/checks', { revision: desk.revision, verses: d.check.split(' ') }));
  else if (b.id === 'check-all') act(() => call('POST', '/api/checks', { revision: desk.revision, verses: desk.gate.unchecked }));
  else if (b.id === 'release') act(() => call('POST', '/api/releases', { revision: desk.revision }));
  else if (b.id === 'all') { all = !all; draw(); }
  else if (b.id === 'reset') {
    if (busy) return;
    notice('');
    editing = null;
    try {
      await call('POST', '/api/reset');
      for (const k in said) delete said[k];
      await load(true);
      if (inOwn) { await example(); drawOwn(); }
      notice('The sample is back at revision 12.');
    } catch (err) { notice(err.message, true); }
  } else if (b.id === 'tab-desk' || b.id === 'tab-own') {
    if (!busy) location.hash = b.id === 'tab-own' ? 'own' : 'ruth';
  } else if (b.id === 'example') { notice(''); await example().catch((err) => notice(err.message, true)); drawOwn(); }
  else if (b.id === 'merge') { await mergeOwn({}); document.querySelector('#own .result')?.scrollIntoView({ block: 'start' }); }
  else if (b.id === 'retry') begin();
  else if (d.go) document.querySelector(`[data-row="${d.go}"]`)?.scrollIntoView({ block: 'start' });
  else if (d.release) usfm(`/api/releases/${d.release}/usfm`).then((t) => download(t, `release-${d.release}.usfm`)).catch(async (err) => { await load().catch(() => {}); notice(err.message, true); });
  else if (b.id === 'save') {
    download(own.result.merged, 'merged.usfm');
  } else if (d.undo) {
    const { [d.undo]: _, ...rest } = own.decisions;
    mergeOwn(rest);
  } else if (d.write) {
    const c = inOwn ? own.result.rows.find((x) => x.label === d.write) : conflict(d.write);
    editing = null;
    const next = { key: d.write, text: c.server || c.incoming };
    editing = next;
    inOwn ? drawOwn() : draw();
    $('wording').focus();
  } else if ('cancel' in d) { editing = null; inOwn ? drawOwn() : draw(); }
  else if (d.take) {
    const text = d.take === 'text' ? $('wording').value : '';
    if (editing && d.take === 'text') editing.text = text;
    if (inOwn) mergeOwn({ ...own.decisions, [d.key]: { take: d.take, text } });
    else act(async () => {
      await call('POST', `/api/conflicts/${conflict(d.key).id}/decision`, { take: d.take, text, revision: desk.revision });
      editing = null;
    });
  }
});

const conflict = (key) => desk.rows.flatMap((r) => r.conflicts).concat(desk.other_conflicts).find((c) => 'c' + c.id === key);

function edited(field, text) { // a result belongs to the texts it was made from
  own[field] = text;
  Object.assign(own, { result: null, decisions: {} });
  editing = null;
  document.querySelector('#own .result')?.remove();
}

document.addEventListener('input', (e) => {
  if (e.target.dataset.field) edited(e.target.dataset.field, e.target.value);
});

document.addEventListener('change', async (e) => {
  const f = e.target.dataset.file;
  if (!f || !e.target.files[0]) return;
  if (e.target.files[0].size > 1 << 20) { notice('A file may have up to 1 MB.', true); return; }
  let text;
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(await e.target.files[0].arrayBuffer());
  } catch {
    e.target.value = '';
    notice('This file is not UTF-8 text, so its letters would be damaged. Save it as UTF-8 and open it again.', true);
    return;
  }
  notice('');
  edited(f, text);
  $('f-' + f).value = own[f];
});

async function begin() {
  notice('');
  $('desk').innerHTML = '<p>Loading the chapter.</p>';
  try {
    await load();
    await show();
  } catch (e) {
    $('desk').innerHTML = '<button id="retry" class="main">Try again</button>';
    notice(e.message, true);
  }
}
begin();
