import { SAMPLE_SCORES, sampleFilm, videoFilm } from './film.mjs';
import { flush } from './outbox.mjs';
import { findReps, frameDifference } from './reps.mjs';
import { startTour } from './tour.mjs';

const FPS = 8;
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const newId = () => [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, '0')).join('');
const read = (key, fallback) => {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
};
const write = (key, value) => {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode: kept in memory only */ }
};

const desk = read('desk', null) || newId();
write('desk', desk);
const state = { drills: [], drill: null, film: null, sample: false, reps: [], selected: -1, sent: null, queue: read('outbox', []), job: 0, playing: false };
const canvas = $('screen');
const ctx = canvas.getContext('2d');

const say = (text) => { $('status').textContent = text; };

function renderDrills() {
  $('drills').replaceChildren(...state.drills.map((d) => el('button', {
    type: 'button', className: d === state.drill ? 'on' : '', textContent: `${d.sport}: ${d.name}`,
    onclick: () => { state.drill = d; reset(); renderDrills(); },
  })));
  $('checklist').replaceChildren(...state.drill.checks.map((c) => el('li', { textContent: c.label })));
}

function reset() {
  state.job += 1;
  pause();
  state.film?.close?.();
  Object.assign(state, { film: null, sample: false, reps: [], selected: -1, sent: null });
  $('review').hidden = true;
  $('result').hidden = true;
  say('');
}

async function show(t) {
  await state.film.seek(t);
  state.film.draw(ctx, canvas.width, canvas.height);
  $('scrub').value = t;
  $('clock').textContent = `${Number(t).toFixed(1)} s`;
}

function pause() {
  state.playing = false;
  state.film?.video?.pause();
  $('play').textContent = 'Play';
}

function play() {
  if (state.playing) return pause();
  state.playing = true;
  $('play').textContent = 'Pause';
  const film = state.film;
  const from = Number($('scrub').value) >= film.duration - 0.1 ? 0 : Number($('scrub').value);
  if (film.video) {
    film.video.currentTime = from;
    film.video.play().catch(pause);
  }
  const started = performance.now();
  const tick = () => {
    if (!state.playing || state.film !== film) return;
    const t = film.video ? film.video.currentTime : from + (performance.now() - started) / 1000;
    if (!film.video) film.seek(t);
    film.draw(ctx, canvas.width, canvas.height);
    $('scrub').value = t;
    $('clock').textContent = `${t.toFixed(1)} s`;
    if (t >= film.duration || film.video?.ended) return pause();
    requestAnimationFrame(tick);
  };
  tick();
}

async function analyse(film, job) {
  const small = el('canvas', { width: 64, height: 36 });
  const c = small.getContext('2d', { willReadFrequently: true });
  const energy = [];
  let last = null;
  const frames = Math.floor(film.duration * FPS);
  for (let i = 0; i < frames; i++) {
    await film.seek(i / FPS);
    if (job !== state.job) return null;
    film.draw(c, small.width, small.height);
    const now = c.getImageData(0, 0, small.width, small.height).data;
    energy.push(last ? frameDifference(last, now) : 0);
    last = now;
    if (i % 8 === 0) {
      say(`Looking for movement on this phone: ${Math.round((100 * i) / frames)} %`);
      await new Promise((r) => setTimeout(r));
    }
  }
  return findReps(energy, FPS);
}

export async function load(make, sample) {
  reset();
  const job = state.job;
  say('Opening the film…');
  try {
    const film = await make();
    if (job !== state.job) return film.close?.();
    Object.assign(state, { film, sample });
    $('review').hidden = false;
    $('film-label').textContent = film.label;
    $('scrub').max = film.duration;
    const marks = await analyse(film, job);
    if (marks === null) return;
    state.reps = marks.map((t) => ({ t, points: null, missed: [] }));
    state.selected = state.reps.length ? 0 : -1;
    await show(state.reps[0]?.t ?? 0);
    say(marks.length
      ? `${marks.length} reps marked from movement in the film. Check each one; it cannot tell a rep from any other movement.`
      : 'No separate bursts of movement found. Scrub to each rep and press Mark rep here.');
    $('fill').hidden = !sample;
    renderReps();
  } catch (e) {
    say(e.message);
  }
}

function select(i) {
  pause();
  state.selected = i;
  renderReps();
  show(state.reps[i].t);
}

function renderReps() {
  $('reps').replaceChildren(...state.reps.map((r, i) => el('button', {
    type: 'button', onclick: () => select(i),
    className: `${i === state.selected ? 'on' : ''} ${r.points === null ? '' : 'scored'}`,
    textContent: `${i + 1} · ${r.t.toFixed(1)} s${r.points === null ? '' : ` · ${r.points}`}`,
  })));
  const rep = state.reps[state.selected];
  $('score').hidden = !rep;
  if (rep) {
    $('rep-title').textContent = `Rep ${state.selected + 1} of ${state.reps.length}`;
    $('outcomes').replaceChildren(...state.drill.outcomes.map((o) => el('button', {
      type: 'button', textContent: o.label, className: rep.points === o.points ? 'on' : '',
      onclick: () => { rep.points = o.points; renderReps(); },
    })));
    $('missed').replaceChildren(...state.drill.checks.map((c) => el('button', {
      type: 'button', textContent: c.label, className: rep.missed.includes(c.id) ? 'bad' : '',
      ariaPressed: String(rep.missed.includes(c.id)),
      onclick: () => {
        rep.missed = rep.missed.includes(c.id) ? rep.missed.filter((m) => m !== c.id) : [...rep.missed, c.id];
        renderReps();
      },
    })));
    $('next').disabled = state.selected >= state.reps.length - 1;
  }
  const left = state.reps.filter((r) => r.points === null).length;
  $('finish').disabled = !state.reps.length || left > 0;
  $('left').textContent = !state.reps.length ? 'Mark a rep first.' : left ? `${left} of ${state.reps.length} reps still need a score.` : 'All reps scored.';
}

function mark() {
  if (!state.film) return;
  pause();
  const t = Math.round(Number($('scrub').value) * 10) / 10;
  if (state.reps.some((r) => Math.abs(r.t - t) < 0.35)) return say('There is already a rep at this moment.');
  if (state.reps.length >= 60) return say('A session holds 60 reps.');
  const rep = { t, points: null, missed: [] };
  state.reps = [...state.reps, rep].sort((a, b) => a.t - b.t);
  state.selected = state.reps.indexOf(rep);
  say(`Rep marked at ${t.toFixed(1)} s.`);
  renderReps();
}

function remove() {
  state.reps.splice(state.selected, 1);
  state.selected = Math.min(state.selected, state.reps.length - 1);
  renderReps();
}

const offline = () => $('offline').checked || !navigator.onLine;

const send = (item) => {
  if (offline()) return Promise.reject(new Error('offline'));
  return fetch('/api/sessions', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Desk': desk }, body: JSON.stringify(item) });
};

function renderQueue() {
  $('queue').textContent = state.queue.length ? `${state.queue.length} session waiting on this phone for a signal.` : '';
  $('retry').hidden = !state.queue.length;
}

let sending = Promise.resolve();
function sync() {
  sending = sending.then(async () => {
    const batch = [...state.queue];
    const out = await flush(batch, send);
    state.queue = [...out.waiting, ...state.queue.filter((q) => !batch.includes(q))];
    write('outbox', state.queue);
    renderQueue();
    const mine = out.sent.find((s) => s.item.id === state.sent?.id);
    if (mine) renderResult(mine.body);
    if (out.refused.length) say(`The server refused a session (${out.refused[0].status}).`);
    if (out.sent.length) await renderCoach();
    return out;
  }).catch((e) => say(e.message));
  return sending;
}

async function finish() {
  const athlete = $('athlete').value.trim() || 'Me';
  const body = { drill: state.drill.id, athlete, duration: state.film.duration, reps: state.reps.map((r) => ({ ...r })) };
  // The same set pressed twice keeps its id; a changed one is a new session, so a sent one is never rewritten.
  const key = JSON.stringify(body);
  if (state.sent?.key !== key) state.sent = { key, id: newId() };
  const item = { id: state.sent.id, ...body };
  state.queue = [...state.queue.filter((q) => q.id !== item.id), item];
  write('outbox', state.queue);
  $('result').hidden = false;
  $('result').replaceChildren(el('h2', { textContent: 'Saved on this phone' }), el('p', { textContent: 'The score appears as soon as the session reaches the coach.' }));
  renderQueue();
  await sync();
  $('result').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function renderResult(row) {
  const s = row.summary;
  const change = s.change === null ? '' : ` (${s.change >= 0 ? '+' : ''}${s.change} points on your last set)`;
  $('result').hidden = false;
  $('result').replaceChildren(
    el('h2', { textContent: `Sent to coach: ${s.pct} %${change}` }),
    el('p', { textContent: `${s.reps} reps · average ${s.average} · best good streak ${s.best_streak} · ${s.clean} with no missed checkpoint · goal ${s.goal_pct} % ${s.met_goal ? 'met' : 'not yet'}` }),
    s.focus
      ? el('p', { className: 'focus', textContent: `Work on next: ${s.focus.label} (missed ${s.focus.count} times). ${s.focus.cue}` })
      : el('p', { className: 'focus', textContent: 'No checkpoint missed in this set.' }),
    el('p', { className: 'note', textContent: 'Sent: rep times, scores and checkpoints. Not sent: the video.' }),
  );
}

async function renderCoach() {
  try {
    const res = await fetch('/api/sessions', { headers: { 'X-Desk': desk } });
    if (!res.ok) throw new Error(String(res.status));
    const rows = await res.json();
    $('sessions').replaceChildren(...rows.map((r) => {
      const drill = state.drills.find((d) => d.id === r.drill);
      return el('li', {}, el('strong', { textContent: `${r.athlete} · ${drill.name} · ${r.summary.pct} %` }),
        el('span', { textContent: `${r.day}${r.sample ? ' · made-up sample' : ''} · ${r.summary.focus ? `work on: ${r.summary.focus.label}` : 'clean set'}` }));
    }));
  } catch {
    $('sessions').replaceChildren(el('li', { textContent: 'The coach list could not be loaded. It loads again after the next send.' }));
  }
}

function fill() {
  const scores = SAMPLE_SCORES[state.drill.id];
  state.reps.forEach((r, i) => {
    const [points, missed] = scores[i % scores.length];
    Object.assign(r, { points, missed: [...missed] });
  });
  renderReps();
  say('Sample scores filled in. Change any of them, then finish the set.');
}

const pick = (input) => {
  const file = input.files[0];
  input.value = '';
  if (file) load(() => videoFilm(file), false);
};

$('record').onchange = (e) => pick(e.target);
$('choose').onchange = (e) => pick(e.target);
$('sample').onclick = () => load(async () => sampleFilm(state.drill.id), true);
$('play').onclick = play;
$('scrub').oninput = (e) => { pause(); show(Number(e.target.value)); };
$('mark').onclick = mark;
$('remove').onclick = remove;
$('next').onclick = () => select(state.selected + 1);
$('fill').onclick = fill;
$('finish').onclick = finish;
$('retry').onclick = sync;
$('offline').onchange = () => { if (!offline()) sync(); };
window.addEventListener('online', sync);
$('tour').onclick = () => startTour();

try {
  state.drills = await (await fetch('/api/drills')).json();
  state.drill = state.drills[0];
  renderDrills();
  renderQueue();
  await renderCoach();
  if (state.queue.length) await sync();
  document.body.dataset.ready = 'yes';
} catch {
  say('The app could not load its drills. Reload the page.');
}
