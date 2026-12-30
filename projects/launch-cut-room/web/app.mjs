import { SAMPLES, hooks, storyboard, withPrompts, checks, fixTiming, handoff, total, starts, shotAt } from "/cut.mjs";

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const SIZES = { "9:16": [360, 640], "1:1": [540, 540], "16:9": [640, 360] };
const KEY = "launch-cut-room";
const canvas = $("view");
const ctx = canvas.getContext("2d");
const form = $("brief");
const media = new Map();
let state = load() || fresh(SAMPLES[0]);
let time = 0;
let playing = null;

function fresh(brief, hookId = "result") {
  const hook = hooks(brief).find((h) => h.id === hookId);
  return { brief: { ...brief }, hookId, board: keyed(storyboard(brief, hook)) };
}

function keyed(board) {
  board.shots.forEach((s) => { s.key = Math.random().toString(36).slice(2); });
  return board;
}

function load() {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY));
    return kept?.board?.shots?.length && kept.brief?.product ? kept : null;
  } catch {
    return null;
  }
}

const save = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch {} };

function fillForm() {
  for (const field of form.elements) if (field.name) field.value = state.brief[field.name];
}

function readForm() {
  const brief = { ...state.brief };
  for (const field of form.elements) if (field.name) brief[field.name] = ["seconds", "bpm"].includes(field.name) ? Number(field.value) : field.value.trim();
  return brief;
}

function rebuild(brief, hookId) {
  stop();
  media.clear();
  state = fresh(brief, hookId);
  time = 0;
  save();
  render();
}

function renderChoices() {
  $("samples").replaceChildren(...SAMPLES.map((s) => el("button", {
    type: "button", textContent: s.product, ariaPressed: String(s.id === state.brief.id),
    onclick: () => { rebuild(s, "result"); fillForm(); },
  })));
  $("hooks").replaceChildren(...hooks(state.brief).map((h) => el("button", {
    type: "button", ariaPressed: String(h.id === state.hookId),
    onclick: () => rebuild(state.brief, h.id),
  }, el("strong", { textContent: h.line }), el("small", { textContent: `${h.angle}: ${h.visual}` }))));
}

function change(edit) {
  stop();
  edit(state.board.shots);
  state.board = withPrompts(state.board);
  time = Math.min(time, total(state.board));
  save();
}

function move(i, to) {
  change((shots) => shots.splice(to, 0, ...shots.splice(i, 1)));
  render();
}

function renderShots() {
  const at = starts(state.board);
  $("shots").replaceChildren(...state.board.shots.map((s, i) => {
    const prompt = () => {
      const now = state.board.shots[i];
      return [el("p", { textContent: `Image: ${now.imagePrompt}` }), el("p", { textContent: `Video: ${now.videoPrompt}` })];
    };
    const body = el("div", {}, ...prompt());
    const refresh = () => { body.replaceChildren(...prompt()); renderCut(); };
    const caption = el("input", { value: s.caption, maxLength: 80, oninput: (e) => { change((shots) => { shots[i].caption = e.target.value; }); refresh(); } });
    const seconds = el("input", { type: "number", min: "0.4", max: "12", step: "0.1", value: String(s.seconds), onchange: (e) => {
      const n = Number(e.target.value);
      change((shots) => { shots[i].seconds = Number.isFinite(n) ? Math.min(12, Math.max(0.4, n)) : shots[i].seconds; });
      render();
    } });
    const visual = el("textarea", { value: s.visual, rows: 2, maxLength: 300, oninput: (e) => { change((shots) => { shots[i].visual = e.target.value; }); refresh(); } });
    const file = el("input", { type: "file", accept: "image/*,video/*", onchange: (e) => attach(s.key, e.target.files[0]) });
    return el("li", { id: `shot-${i}` },
      el("div", { className: "shothead" },
        el("strong", { textContent: `${i + 1}. ${s.role} at ${at[i].toFixed(1)}s` }),
        el("span", {},
          el("button", { type: "button", textContent: "↑", ariaLabel: `Move shot ${i + 1} up`, disabled: i === 0, onclick: () => move(i, i - 1) }), " ",
          el("button", { type: "button", textContent: "↓", ariaLabel: `Move shot ${i + 1} down`, disabled: i === state.board.shots.length - 1, onclick: () => move(i, i + 1) }))),
      el("div", { className: "pair" }, el("label", {}, "Caption", caption), el("label", {}, "Seconds", seconds)),
      el("details", {}, el("summary", { textContent: "Shot, prompts and your clip" }),
        el("label", {}, "On screen", visual), body, el("p", { textContent: `Sound: ${s.sound}. Camera: ${s.move}.` }),
        el("label", {}, "Your generated clip or picture", file)));
  }));
}

function attach(key, file) {
  if (!file) return;
  const video = file.type.startsWith("video/");
  const node = video ? Object.assign(document.createElement("video"), { muted: true, playsInline: true, loop: true, preload: "auto" }) : new Image();
  node.addEventListener(video ? "loadeddata" : "load", () => draw());
  node.src = URL.createObjectURL(file);
  media.set(key, node);
}

function wrap(text, width) {
  const lines = [""];
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const next = `${lines.at(-1)} ${word}`.trim();
    if (lines.at(-1) && ctx.measureText(next).width > width) lines.push(word);
    else lines[lines.length - 1] = next;
  }
  return lines;
}

function blob(x, y, r, hue) {
  ctx.fillStyle = `hsl(${hue} 80% 62%)`;
  ctx.beginPath();
  ctx.ellipse(x, y, r, r * 0.86, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#14141c";
  for (const side of [-1, 1]) {
    ctx.beginPath();
    ctx.arc(x + side * r * 0.32, y - r * 0.12, r * 0.1, 0, Math.PI * 2);
    ctx.fill();
  }
}

function placeholder(s, i, p, w, h) {
  const hue = (i * 47 + 210) % 360;
  const back = ctx.createLinearGradient(0, 0, w, h);
  back.addColorStop(0, `hsl(${hue} 45% 24%)`);
  back.addColorStop(1, `hsl(${(hue + 60) % 360} 50% 10%)`);
  ctx.fillStyle = back;
  ctx.fillRect(-w, -h, w * 3, h * 3);
  const r = Math.min(w, h) * 0.24;
  const warm = (hue + 180) % 360;
  if (s.scene === "grid") {
    for (let n = 0; n < 4; n++) blob(w * (0.28 + 0.44 * (n % 2)), h * (0.28 + 0.34 * (n >> 1)), r * (Math.floor(p * 4) === n ? 0.8 : 0.6), (warm + n * 80) % 360);
  } else if (s.scene === "split") {
    ctx.fillStyle = "#565862";
    ctx.fillRect(0, 0, w / 2, h);
    blob(w * 0.25, h * 0.45, r * 0.7, 40);
    blob(w * 0.75, h * 0.45 - Math.sin(p * Math.PI * 4) * 10, r * 0.85, warm);
  } else if (s.scene === "phone") {
    ctx.fillStyle = "#0b0b10";
    ctx.beginPath();
    ctx.roundRect(w * 0.24, h * 0.14, w * 0.52, h * 0.66, 24);
    ctx.fill();
    blob(w * 0.5, h * 0.4, r * 0.7, warm);
    ctx.fillStyle = "#ffb23e";
    ctx.beginPath();
    ctx.arc(w * 0.5, h * 0.67, r * (0.22 + 0.06 * Math.sin(p * Math.PI * 6)), 0, Math.PI * 2);
    ctx.fill();
  } else {
    if (s.scene === "burst") {
      ctx.strokeStyle = `hsl(${warm} 90% 70% / .55)`;
      ctx.lineWidth = 5;
      for (let n = 0; n < 14; n++) {
        const a = (n / 14) * Math.PI * 2 + p;
        ctx.beginPath();
        ctx.moveTo(w / 2 + Math.cos(a) * r * 1.25, h * 0.45 + Math.sin(a) * r * 1.25);
        ctx.lineTo(w / 2 + Math.cos(a) * r * (1.5 + p), h * 0.45 + Math.sin(a) * r * (1.5 + p));
        ctx.stroke();
      }
    }
    blob(w / 2, h * 0.45 - (s.scene === "burst" ? Math.abs(Math.sin(p * Math.PI * 3)) * r * 0.3 : 0), s.scene === "cta" ? r * 0.8 : r, warm);
  }
}

function draw() {
  const { board } = state;
  const [w, h] = SIZES[board.brief.shape];
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  const { index, progress: p } = shotAt(board, time);
  const s = board.shots[index];
  const zoom = /push out/.test(s.move) ? 1.14 - 0.12 * p : /crash/.test(s.move) ? 1 + 0.3 * Math.min(1, p * 4) : /locked|hold/.test(s.move) ? 1 : 1 + 0.12 * p;
  const pan = /slide|orbit|pan/.test(s.move) ? (p - 0.5) * w * 0.08 : /handheld/.test(s.move) ? Math.sin(p * 30) * 4 : 0;
  ctx.save();
  ctx.translate(w / 2 + pan, h / 2);
  ctx.scale(zoom, zoom);
  ctx.translate(-w / 2, -h / 2);
  const own = media.get(s.key);
  const ow = own?.videoWidth || own?.naturalWidth;
  if (ow) {
    const oh = own.videoHeight || own.naturalHeight;
    const scale = Math.max(w / ow, h / oh);
    ctx.drawImage(own, (w - ow * scale) / 2, (h - oh * scale) / 2, ow * scale, oh * scale);
  } else placeholder(s, index, p, w, h);
  ctx.restore();
  ctx.textAlign = "center";
  ctx.font = `800 ${Math.round(Math.min(w, h) * 0.085)}px system-ui, sans-serif`;
  const lines = wrap(s.caption, w * 0.86);
  const size = Math.min(w, h) * 0.105;
  lines.forEach((line, n) => {
    const y = h * 0.82 - (lines.length - 1 - n) * size;
    ctx.lineWidth = 7;
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#000";
    ctx.strokeText(line, w / 2, y);
    ctx.fillStyle = "#fff";
    ctx.fillText(line, w / 2, y);
  });
  if (s.role === "cta") {
    ctx.fillStyle = "#ffb23e";
    ctx.fillText(board.brief.product, w / 2, h * 0.18);
  }
  if (!ow) {
    ctx.font = "12px system-ui, sans-serif";
    ctx.fillStyle = "rgb(255 255 255 / .7)";
    ctx.fillText(`placeholder for shot ${index + 1}: ${s.move}`, w / 2, h - 10);
  }
  $("scrub").value = String(time);
  $("clock").textContent = `${time.toFixed(1)} / ${total(board).toFixed(1)}s, shot ${index + 1}`;
  document.querySelectorAll("#shots li").forEach((li, n) => li.classList.toggle("now", n === index));
  for (const [key, node] of media) {
    if (!node.play) continue;
    if (playing && key === s.key) { if (node.paused) { node.currentTime = 0; node.play().catch(() => {}); } }
    else if (!node.paused) node.pause();
  }
}

function click(audio, out, when, strong) {
  const tone = audio.createOscillator();
  const gain = audio.createGain();
  tone.frequency.setValueAtTime(strong ? 180 : 110, when);
  tone.frequency.exponentialRampToValueAtTime(45, when + 0.12);
  gain.gain.setValueAtTime(strong ? 0.6 : 0.25, when);
  gain.gain.exponentialRampToValueAtTime(0.001, when + 0.14);
  tone.connect(gain);
  out.forEach((node) => gain.connect(node));
  tone.start(when);
  tone.stop(when + 0.15);
}

function start(from, recording) {
  stop();
  const length = total(state.board);
  const run = { from: from >= length - 0.05 ? 0 : from, at: performance.now() };
  if ($("sound").checked && window.AudioContext) {
    run.audio = new AudioContext();
    const out = [run.audio.destination];
    if (recording) { run.sink = run.audio.createMediaStreamDestination(); out.push(run.sink); }
    const beat = 60 / state.board.brief.bpm;
    const cuts = starts(state.board);
    for (let t = Math.ceil(run.from / beat - 1e-6) * beat; t < length - 0.01; t += beat) {
      click(run.audio, out, run.audio.currentTime + t - run.from, cuts.some((c) => Math.abs(c - t) < 0.02));
    }
  }
  playing = run;
  $("play").textContent = "Pause";
  const tick = () => {
    if (playing !== run) return;
    time = Math.min(length, run.from + (performance.now() - run.at) / 1000);
    draw();
    if (time >= length) return stop();
    run.frame = requestAnimationFrame(tick);
  };
  tick();
  return run;
}

function stop() {
  if (!playing) return;
  const run = playing;
  playing = null;
  cancelAnimationFrame(run.frame);
  run.audio?.close();
  if (run.recorder?.state === "recording") run.recorder.stop();
  $("play").textContent = "Play";
  for (const node of media.values()) node.pause?.();
}

function offer(data, name) {
  const link = el("a", { href: URL.createObjectURL(data), download: name, textContent: `Save ${name}` });
  document.body.append(link);
  link.click();
  return link;
}

function record() {
  const note = $("recordNote");
  const type = window.MediaRecorder && ["video/mp4", "video/webm;codecs=vp9,opus", "video/webm"].find((t) => MediaRecorder.isTypeSupported(t));
  if (!type || !canvas.captureStream) { note.textContent = "This browser cannot record video. The shot sheet still works."; return; }
  stop();
  time = 0;
  draw();
  const stream = canvas.captureStream(30);
  const chunks = [];
  const run = start(0, true);
  run.sink?.stream.getAudioTracks().forEach((track) => stream.addTrack(track));
  const recorder = new MediaRecorder(stream, { mimeType: type });
  run.recorder = recorder;
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = () => {
    $("record").disabled = false;
    if (time < total(state.board)) { note.textContent = "Recording stopped before the end; nothing saved."; return; }
    const link = offer(new Blob(chunks, { type }), `launch-cut.${type.includes("mp4") ? "mp4" : "webm"}`);
    note.replaceChildren("Video ready. ", link);
  };
  recorder.start();
  $("record").disabled = true;
  note.textContent = "Recording in real time, keep this tab open.";
}

function renderCut() {
  $("checks").replaceChildren(...checks(state.board).map((c) => el("li", { className: c.ok ? "good" : "bad" },
    el("b", { textContent: `${c.ok ? "Pass" : "Fix"}: ${c.label}` }), el("span", { textContent: c.note }))));
  $("scrub").max = String(total(state.board));
  if (!$("sheet").hidden) $("sheet").textContent = handoff(state.board);
  draw();
}

function render() {
  renderChoices();
  renderShots();
  renderCut();
}

const TOUR = [
  ["briefBox", "build", "Start from the message", "Pick one of the sample products, or type your own launch message. Then press Write the storyboard."],
  ["hookBox", null, "Choose how it opens", "Five openings for the same message. Tap one and the storyboard is rewritten around it."],
  ["boardBox", null, "Edit the shots", "Each shot has a caption, a length and ready image and video prompts. Open a shot to read them or to drop in your own clip."],
  ["checkBox", "rush", "Break the edit", "Press Try a rushed edit. Watch the checks name the shots that are too short, too long or off the beat."],
  ["checkBox", "fix", "Repair it", "Press Fix timing. Cuts move back onto the beat and captions get time to be read."],
  ["previewBox", "play", "Watch it", "Press Play. The frames are placeholders until you attach clips. Save as video records what you see."],
  ["handBox", "sheet", "Hand it over", "Press Show the shot sheet: every shot with timing, caption, camera, sound and prompts."],
];
let step = null;

function tour(next) {
  step = next;
  document.querySelectorAll(".pointed").forEach((n) => n.classList.remove("pointed"));
  $("tour").hidden = step === null;
  document.body.classList.toggle("touring", step !== null);
  if (step === null) return;
  const [box, press, title, text] = TOUR[step];
  $("tourCount").textContent = `Step ${step + 1} of ${TOUR.length}`;
  $("tourTitle").textContent = title;
  $("tourText").textContent = text;
  $("tourBack").disabled = step === 0;
  $("tourNext").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  const button = press && document.querySelector(`[data-tour="${press}"]`);
  button?.classList.add("pointed");
  (button || $(box)).scrollIntoView({ block: button ? "center" : "start" });
}

form.onsubmit = (e) => {
  e.preventDefault();
  const brief = readForm();
  if (SAMPLES.some((s) => s.id === brief.id && s.product !== brief.product)) delete brief.id;
  rebuild(brief, state.hookId);
  $("hookBox").scrollIntoView({ behavior: "smooth" });
};
$("play").onclick = () => (playing ? stop() : start(time));
$("scrub").oninput = (e) => { stop(); time = Number(e.target.value); draw(); };
$("record").onclick = record;
$("rush").onclick = () => {
  change((shots) => {
    shots[0].seconds = 0.4;
    shots[1].seconds = 5.3;
    shots[2].caption = "Now watch every single little detail change right before your very eyes";
    shots[2].seconds = 1;
  });
  render();
};
$("fix").onclick = () => {
  stop();
  state.board = fixTiming(state.board);
  time = 0;
  save();
  render();
};
$("copy").onclick = () => {
  $("sheet").hidden = !$("sheet").hidden;
  $("copy").textContent = $("sheet").hidden ? "Show the shot sheet" : "Hide the shot sheet";
  renderCut();
};
$("download").onclick = () => offer(new Blob([handoff(state.board)], { type: "text/markdown" }), "shot-sheet.md").remove();
$("tourStart").onclick = () => tour(0);
$("tourBack").onclick = () => tour(step - 1);
$("tourNext").onclick = () => tour(step === TOUR.length - 1 ? null : step + 1);
$("tourEnd").onclick = () => tour(null);
fillForm();
render();
