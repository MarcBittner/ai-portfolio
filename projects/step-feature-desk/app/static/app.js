'use strict';
const $ = (s) => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k === 'onclick' ? n.addEventListener('click', v) : n.setAttribute(k, v);
  n.append(...kids);
  return n;
};
let samples = {}, fields = [], data = null, marked = new Set(), yaw = -0.6, pitch = 0.95, ids = null, seq = 0;

async function analyse(body) {
  const mine = ++seq;
  $('#error').hidden = true;
  $('#summary').textContent = 'Reading the part…';
  let result;
  try {
    const res = await fetch('api/analyze', { method: 'POST', body: JSON.stringify(body) });
    result = await res.json();
    if (!res.ok) throw new Error(result.error);
  } catch (err) {
    if (mine !== seq) return;
    $('#error').textContent = err.message || 'The server did not answer. Try again.';
    $('#error').hidden = false;
    $('#summary').textContent = data ? 'Showing the last part that was read.' : 'No part read yet.';
    return;
  }
  if (mine !== seq) return;
  data = result;
  mark([], 'Drag to turn. Tap a face to see what is known about it.');
  show();
}

function item(cls, title, detail, faces) {
  const b = el('button', { type: 'button', class: `item ${cls}` }, title, el('small', {}, detail));
  b.addEventListener('click', () => {
    document.querySelectorAll('.item.on').forEach((n) => n.classList.remove('on'));
    b.classList.add('on');
    mark(faces, faces.length ? `Marked in the view: ${faces.join(' ')}` : 'No single face for this step.');
    if (innerWidth < 900) $('#view').scrollIntoView({ behavior: 'smooth' });
  });
  return b;
}
const faceText = (f) => (f.length > 8 ? `${f.slice(0, 8).join(' ')} and ${f.length - 8} more` : f.join(' '));

function show() {
  const fails = data.findings.filter((f) => f.severity === 'fail').length;
  const unread = data.unread.reduce((n, u) => n + u.faces.length, 0);
  const counts = `${fails} to fix, ${data.findings.length - fails} to look at.`;
  $('#summary').textContent = (unread ? `Only partly read: ${unread} of ${data.faces.length} faces not read, and the checks do not cover them. ` : '') +
    `${data.size.join(' × ')} mm, ${data.faces.length} faces, ${data.features.length} features. ` +
    (unread ? `In the faces read: ${counts}` : counts);

  const checks = $('#findings');
  checks.replaceChildren();
  for (const u of data.unread) checks.append(item('warn', `Not read: ${u.faces.length} face(s), ${u.surface}`, 'The checks below do not cover these.', u.faces));
  if (!data.thickness_complete) checks.append(item('warn', 'Thickness check incomplete', 'The part is too detailed for this demo’s time limit.', []));
  for (const f of data.findings) checks.append(item(f.severity, f.text, `${f.severity === 'fail' ? 'Fix' : 'Look'} · faces ${faceText(f.faces)}`, f.faces));
  checks.append(el('h2', {}, 'Rules checked'));
  for (const c of data.checks) {
    const hit = c.findings.length;
    checks.append(el('p', { class: 'small' }, `${hit ? '✗' : '✓'} ${c.label}${hit ? ` (${hit} found)` : ''}`));
  }

  const m = $('#measures');
  m.replaceChildren(el('h2', {}, 'Features'));
  for (const f of data.features) {
    const rest = Object.entries(f).filter(([k]) => !['type', 'faces', 'id', 'floor', 'centre'].includes(k))
      .map(([k, v]) => `${k.replace('_', ' ')} ${v}`).join(', ');
    m.append(item('note', `${f.id} ${f.type}`, `${rest} · faces ${faceText(f.faces)}`, f.faces));
  }
  m.append(el('h2', {}, 'Measures, with ISO 2768-1 medium tolerance'));
  for (const x of data.measures) m.append(item('pass', `${x.name}: ${x.value}${x.tolerance ? ` ± ${x.tolerance}` : ''} mm`, `faces ${faceText(x.faces)}`, x.faces));

  const p = $('#plan');
  const removed = data.plan.removed_percent;
  p.replaceChildren(el('p', {}, `Stock ${data.plan.stock_mm.join(' × ')} mm` + (removed === null ? '' : `, about ${removed}% cut away`) + `. ${data.plan.note}`));
  for (const s of data.plan.steps) {
    p.append(item(s.hold.length ? 'fail' : 'pass', `${s.n}. ${s.op}`,
      `setup ${s.setup} · ${s.tool} · ${s.why}${s.hold.length ? ` · on hold: ${s.hold.join(' ')}` : ''}`, s.faces));
  }

  $('#drawing').innerHTML = data.drawing;
  $('#drawing').querySelectorAll('text[data-faces]').forEach((t) => t.addEventListener('click', () => {
    const faces = t.dataset.faces.split(' ');
    mark(faces, `Marked in the view: ${faces.join(' ')}`);
    if (innerWidth < 900) $('#view').scrollIntoView({ behavior: 'smooth' });
  }));
  $('#text').textContent = data.record;
}

function mark(faces, words) {
  marked = new Set(faces);
  $('#picked').textContent = words;
  draw();
}

function draw() {
  if (!data) return;
  const canvas = $('#canvas');
  const scale = Math.min(devicePixelRatio || 1, 2);
  const w = Math.round(canvas.clientWidth * scale), h = Math.round(canvas.clientHeight * scale);
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(w, h);
  const depth = new Float32Array(w * h).fill(-Infinity);
  ids = new Int16Array(w * h).fill(-1);
  const c = data.low.map((v, k) => (v + data.high[k]) / 2);
  const zoom = 0.92 * Math.min(w, h) / Math.hypot(...data.size);
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const project = (x, y, z) => {
    x -= c[0]; y -= c[1]; z -= c[2];
    const x1 = x * cy - y * sy, y1 = x * sy + y * cy;
    return [w / 2 + x1 * zoom, h / 2 - (y1 * cp + z * sp) * zoom, (-y1 * sp + z * cp)];
  };
  data.faces.forEach((face, index) => {
    const t = face.tris, on = marked.has(face.id);
    for (let i = 0; i < t.length; i += 9) {
      const a = project(t[i], t[i + 1], t[i + 2]), b = project(t[i + 3], t[i + 4], t[i + 5]), d = project(t[i + 6], t[i + 7], t[i + 8]);
      const area = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]);
      if (area >= 0) continue;
      const ux = t[i + 3] - t[i], uy = t[i + 4] - t[i + 1], uz = t[i + 5] - t[i + 2];
      const vx = t[i + 6] - t[i], vy = t[i + 7] - t[i + 1], vz = t[i + 8] - t[i + 2];
      const n = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
      const len = Math.hypot(...n) || 1;
      const light = 0.45 + 0.55 * Math.abs((n[0] * 0.35 - n[1] * 0.55 + n[2] * 0.76) / len);
      const rgb = (on ? [245, 158, 11] : [150, 170, 195]).map((v) => v * light);
      const x0 = Math.max(0, Math.floor(Math.min(a[0], b[0], d[0]))), x1 = Math.min(w - 1, Math.ceil(Math.max(a[0], b[0], d[0])));
      const y0 = Math.max(0, Math.floor(Math.min(a[1], b[1], d[1]))), y1 = Math.min(h - 1, Math.ceil(Math.max(a[1], b[1], d[1])));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const px = x + 0.5, py = y + 0.5;
        const wa = ((d[0] - b[0]) * (py - b[1]) - (d[1] - b[1]) * (px - b[0])) / area;
        const wb = ((a[0] - d[0]) * (py - d[1]) - (a[1] - d[1]) * (px - d[0])) / area;
        const wd = 1 - wa - wb;
        if (wa < -0.001 || wb < -0.001 || wd < -0.001) continue;
        const z = wa * a[2] + wb * b[2] + wd * d[2], at = y * w + x;
        if (z <= depth[at]) continue;
        depth[at] = z; ids[at] = index;
        img.data.set([rgb[0], rgb[1], rgb[2], 255], at * 4);
      }
    }
  });
  ctx.putImageData(img, 0, 0);
  ctx.strokeStyle = '#1b2430';
  ctx.lineWidth = scale;
  const near = Math.max(...data.size) * 0.004;
  for (const e of data.edges) {
    for (let i = 1; i < e.points.length; i++) {
      const p = e.points[i - 1], q = e.points[i];
      const pieces = e.points.length > 2 ? 1 : 16;
      for (let j = 0; j < pieces; j++) {
      const a = project(...p.map((v, k) => v + (q[k] - v) * j / pieces)), b = project(...p.map((v, k) => v + (q[k] - v) * (j + 1) / pieces));
      const x = Math.round((a[0] + b[0]) / 2), y = Math.round((a[1] + b[1]) / 2), z = (a[2] + b[2]) / 2;
      let seen = false;
      for (let dy = -1; dy <= 1 && !seen; dy++) for (let dx = -1; dx <= 1; dx++) {
        const k = (y + dy) * w + x + dx;
        if (depth[k] <= z + near) { seen = true; break; }
      }
      if (seen) { ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); }
      }
    }
  }
}

function about(face) {
  const size = face.radius ? `radius ${face.radius} mm` : face.normal ? `facing ${face.normal.join(', ')}` : '';
  const found = data.findings.filter((f) => f.faces.includes(face.id)).map((f) => f.text);
  const part = data.features.filter((f) => f.faces.includes(face.id)).map((f) => `${f.id} ${f.type}`);
  return `Face ${face.id}: ${face.surface} ${size}. ${part.length ? `Part of ${part.join(', ')}. ` : ''}${found.length ? found.join(' ') : 'No finding.'}`;
}

function turn(canvas) {
  let last = null, moved = 0, frame = 0;
  const again = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; draw(); }); };
  canvas.addEventListener('pointerdown', (e) => { last = [e.clientX, e.clientY]; moved = 0; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => {
    if (!last) return;
    const dx = e.clientX - last[0], dy = e.clientY - last[1];
    moved += Math.abs(dx) + Math.abs(dy);
    yaw += dx * 0.01; pitch = Math.max(-1.55, Math.min(1.55, pitch - dy * 0.01));
    last = [e.clientX, e.clientY];
    again();
  });
  canvas.addEventListener('pointerup', (e) => {
    last = null;
    if (moved > 8 || !ids) return;
    const r = canvas.getBoundingClientRect();
    const x = Math.floor((e.clientX - r.left) * canvas.width / r.width), y = Math.floor((e.clientY - r.top) * canvas.height / r.height);
    const face = data.faces[ids[y * canvas.width + x]];
    face ? mark([face.id], about(face)) : mark([], 'No face there.');
  });
  canvas.addEventListener('pointercancel', () => { last = null; });
  canvas.addEventListener('keydown', (e) => {
    const step = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, 0.15], ArrowDown: [0, -0.15] }[e.key];
    if (!step) return;
    e.preventDefault();
    yaw += step[0]; pitch = Math.max(-1.55, Math.min(1.55, pitch + step[1]));
    again();
  });
  new ResizeObserver(again).observe(canvas);
}

function tab(name) {
  document.querySelectorAll('.tab').forEach((t) => { t.hidden = t.id !== name; });
  document.querySelectorAll('[data-tab]').forEach((b) => {
    b.classList.toggle('on', b.dataset.tab === name);
    b.setAttribute('aria-selected', b.dataset.tab === name);
  });
}

async function sample(key) {
  document.querySelectorAll('#samples button').forEach((b) => b.classList.toggle('on', b.dataset.key === key));
  for (const f of fields) $(`#f-${f.key}`).value = samples[key][f.key];
  await analyse({ params: samples[key] });
}

const TOUR = [
  ['The server has just written a STEP file for a made-up mounting plate, then read it back as text. Everything on this page comes from that file.', '#view', () => sample('plate').then(() => tab('findings'))],
  ['Now a sensor housing with problems. Each red card is a rule it breaks, computed from the faces: thin walls, a thin floor, a deep pocket with small corners.', '#right', () => sample('housing').then(() => tab('findings'))],
  ['Tap a finding and its faces turn orange in the view. The numbers such as #504 are the entity numbers in the STEP file.', '#view', () => { const b = $('#findings .item.fail'); if (b) b.click(); }],
  ['Measures lists the holes, the pocket and the radii found in the geometry, each with a general tolerance.', '#right', () => tab('measures')],
  ['The process plan is drawn from the features. A step with an open finding on its faces is marked on hold.', '#right', () => tab('plan')],
  ['A dimensioned drawing is made from the same geometry, with hidden edges dashed.', '#right', () => tab('drawing')],
  ['For an AI: the same facts as short text, ready to give to a model in place of thousands of raw entities.', '#right', () => tab('record')],
  ['Change a dimension and rebuild: set the pocket corner radius to 6 and the pocket depth to 10, and watch the findings change. You can also read your own STEP file.', '#editor', () => { $('#editor').open = true; tab('findings'); }],
];
let at = -1;
async function tour(n) {
  document.querySelectorAll('.mark').forEach((e) => e.classList.remove('mark'));
  at = n;
  const on = n >= 0 && n < TOUR.length;
  $('#tour').hidden = !on;
  document.body.classList.toggle('touring', on);
  if (!on) return;
  const [words, where, act] = TOUR[n];
  $('#tour-text').textContent = words;
  $('#tour-count').textContent = `${n + 1} of ${TOUR.length}`;
  $('#tour-next').textContent = n === TOUR.length - 1 ? 'Finish' : 'Next';
  $('#tour-next').disabled = true;
  await act();
  $('#tour-next').disabled = false;
  if (at !== n) return;
  $(where).classList.add('mark');
  $(where).scrollIntoView({ behavior: 'smooth', block: 'start' });
}

async function start() {
  turn($('#canvas'));
  document.querySelectorAll('[data-tab]').forEach((b) => b.addEventListener('click', () => tab(b.dataset.tab)));
  tab('findings');
  ({ samples, fields } = await (await fetch('api/samples')).json());
  for (const [key, p] of Object.entries(samples)) {
    $('#samples').append(el('button', { type: 'button', 'data-key': key, onclick: () => sample(key) }, p.name));
  }
  for (const f of fields) {
    $('#fields').append(el('label', {}, el('span', {}, f.label),
      el('input', { id: `f-${f.key}`, type: 'number', min: f.min, max: f.max, step: 'any', required: '' })));
  }
  $('#params').addEventListener('submit', (e) => {
    e.preventDefault();
    analyse({ params: Object.fromEntries(fields.map((f) => [f.key, Number($(`#f-${f.key}`).value)])) });
  });
  $('#upload').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 400000) {
      $('#error').textContent = 'That file is over 400 kB.';
      $('#error').hidden = false;
      return;
    }
    document.querySelectorAll('#samples button').forEach((b) => b.classList.remove('on'));
    analyse({ step: await file.text() });
  });
  $('#download').addEventListener('click', () => {
    if (!data) return;
    const a = el('a', { href: URL.createObjectURL(new Blob([data.step], { type: 'model/step' })), download: 'part.step' });
    a.click();
    URL.revokeObjectURL(a.href);
  });
  $('#copy').addEventListener('click', async () => {
    await navigator.clipboard.writeText(data.record);
    $('#copy').textContent = 'Copied';
    setTimeout(() => { $('#copy').textContent = 'Copy the text'; }, 1500);
  });
  $('#tour-start').addEventListener('click', () => tour(0));
  $('#tour-next').addEventListener('click', () => tour(at + 1));
  $('#tour-end').addEventListener('click', () => tour(-1));
  await sample('plate');
}
start();
