export const SAMPLES = [
  { id: "pets", product: "Pawreel", message: "Turn one pet photo into a dancing video", audience: "pet owners", subject: "a scruffy terrier", cta: "Make yours dance", seconds: 15, shape: "9:16", bpm: 120, look: "bright kitchen, morning sun, handheld realism" },
  { id: "tunes", product: "Humline", message: "Hum a melody and get a finished song", audience: "people who sing in the car", subject: "a driver humming at a red light", cta: "Hum your first song", seconds: 15, shape: "9:16", bpm: 96, look: "night drive, neon reflections, shallow focus" },
  { id: "minis", product: "Deskling", message: "Turn a sketch into a printable desk figure", audience: "tabletop players", subject: "a pencil sketch of a tiny dragon", cta: "Print your sketch", seconds: 15, shape: "9:16", bpm: 144, look: "warm workshop, macro lens, soft dust in the light" },
];

export const MAX_SHOT = 4;
export const WORDS_PER_SECOND = 3.5;
export const words = (text) => String(text).trim().split(/\s+/).filter(Boolean).length;
const round = (n) => Math.round(n * 10000) / 10000;
const short = (text, n) => String(text).trim().split(/\s+/).slice(0, n).join(" ").replace(/[.,;:]$/, "");
const lower = (text) => text.charAt(0).toLowerCase() + text.slice(1);

export function hooks(brief) {
  const thing = short(brief.subject, 9);
  return [
    { id: "result", angle: "Result first", line: "Wait. That was one tap?", visual: `The finished result, already moving: ${thing} comes fully alive`, scene: "burst" },
    { id: "before", angle: "Before and after", line: "Before. After. Watch this.", visual: `Split frame, ${thing} untouched on the left and transformed on the right`, scene: "split" },
    { id: "dare", angle: "Dare", line: "Bet you can't watch just once", visual: `Extreme close-up on ${thing} as it does something impossible`, scene: "burst" },
    { id: "pov", angle: "Point of view", line: "POV: your idea just woke up", visual: `First-person view, a thumb taps the screen and ${thing} jumps out of it`, scene: "phone" },
    { id: "ask", angle: "Question", line: "What would you make first?", visual: `A wall of different takes on ${thing}, each one odder than the last`, scene: "grid" },
  ];
}

function beats(brief, hook) {
  const { product, message, audience, subject, cta } = brief;
  const shot = (role, caption, visual, scene, move, sound, weight) => ({ role, caption, visual, scene, move, sound, weight });
  const open = shot("hook", hook.line, hook.visual, hook.scene, "crash zoom in", "hit on frame one, no intro", 2);
  const start = shot("before", "You start with this", `The plain starting point: ${subject}, nothing added`, "flat", "locked off", "room tone, music drops out", 2);
  const act = shot("action", `Open ${short(product, 3)}. Tap once.`, `Hands on a phone, ${product} open, one large button pressed`, "phone", "slow push in", "tap, riser starts", 2);
  const reveal = shot("reveal", short(message, 10), `The change happens in one move: ${lower(message)}`, "burst", "whip pan into orbit", "drop, full beat", 3);
  const wow = shot("payoff", "Then push it further", `The same ${subject} in a wilder second version, a detail nobody expects`, "burst", "orbit left", "layered hit", 3);
  const many = shot("range", `Made for ${short(audience, 7)}`, `Four quick takes by different ${audience}`, "grid", "hold, cut inside the frame", "one hit per take", 2);
  const detail = shot("detail", "Look at the details", `Macro pass over the result made from ${subject}`, "flat", "macro slide", "soft shimmer", 2);
  const react = shot("reaction", "Yes, people will ask how", "A friend watches the screen, eyes widen, grabs the phone", "phone", "handheld", "laugh, music ducks", 2);
  const loop = shot("loop", "Wait for the last one", "The result breaks the frame and lands where the first shot begins", "split", "reverse push out", "rewind into the opening hit", 2);
  const end = shot("cta", short(cta, 6), `${product} name large over the best frame, one button: ${cta}`, "cta", "gentle push in", "final hit, short tail", 2);
  if (brief.seconds <= 10) return [open, start, reveal, wow, end];
  if (brief.seconds <= 15) return [open, start, act, reveal, wow, end];
  return [open, start, act, reveal, detail, wow, react, many, loop, end];
}

export function allocate(shots, seconds, bpm) {
  const beat = 60 / bpm;
  const most = Math.floor(MAX_SHOT / beat + 1e-9);
  const least = shots.map((s) => Math.min(most, Math.max(2, Math.ceil(words(s.caption) / WORDS_PER_SECOND / beat - 1e-9))));
  const target = Math.round(seconds / beat);
  const sum = shots.reduce((n, s) => n + s.weight, 0) || 1;
  const want = shots.map((s) => (s.weight / sum) * target);
  const got = shots.map((_, i) => Math.min(most, Math.max(least[i], Math.round(want[i]))));
  let diff = target - got.reduce((a, b) => a + b, 0);
  while (diff !== 0) {
    const step = Math.sign(diff);
    let pick = -1;
    for (let i = 0; i < got.length; i++) {
      if (step > 0 ? got[i] >= most : got[i] <= least[i]) continue;
      if (pick < 0 || (want[i] - got[i]) * step > (want[pick] - got[pick]) * step) pick = i;
    }
    if (pick < 0) break;
    got[pick] += step;
    diff -= step;
  }
  return got.map((n) => round(n * beat));
}

export function prompts(brief, s) {
  return {
    imagePrompt: `${s.visual}. Product: ${brief.product}. Look: ${brief.look}. ${brief.shape} keyframe, one clear subject, space for a caption in the lower third, no text in the image.`,
    videoPrompt: `Animate the keyframe: ${s.visual}. Camera: ${s.move}. ${s.seconds}s clip, ${brief.shape}, keep the subject's face and shape consistent across frames, no captions.`,
  };
}

export const withPrompts = (board) => ({ ...board, shots: board.shots.map((s) => ({ ...s, ...prompts(board.brief, s) })) });

export function storyboard(brief, hook) {
  const shots = beats(brief, hook);
  const seconds = allocate(shots, brief.seconds, brief.bpm);
  return withPrompts({ brief: { ...brief }, shots: shots.map((s, i) => ({ ...s, seconds: seconds[i] })) });
}

export const total = (board) => round(board.shots.reduce((n, s) => n + s.seconds, 0));

export function starts(board) {
  let t = 0;
  return board.shots.map((s) => { const at = t; t += s.seconds; return round(at); });
}

export function shotAt(board, time) {
  const at = starts(board);
  let index = 0;
  for (let i = 0; i < at.length; i++) if (time >= at[i] - 1e-6) index = i;
  const s = board.shots[index];
  return { index, progress: s ? Math.min(1, Math.max(0, (time - at[index]) / s.seconds)) : 0 };
}

export function checks(board) {
  const { shots, brief } = board;
  const beat = 60 / brief.bpm;
  const at = starts(board);
  const list = (test) => shots.map((s, i) => (test(s, i) ? i + 1 : 0)).filter(Boolean);
  const row = (id, label, bad, good, fail) => ({ id, label, ok: bad.length === 0, note: bad.length === 0 ? good : `${fail} Shot ${bad.join(", ")}.` });
  const first = shots[0];
  const off = list((s, i) => Math.abs((at[i] + s.seconds) / beat - Math.round((at[i] + s.seconds) / beat)) > 0.01);
  const long = Math.abs(total(board) - brief.seconds) > 0.05;
  return [
    row("hook", "Hook lands fast", first && words(first.caption) > 0 && words(first.caption) <= 7 && first.seconds <= 2.5 ? [] : [1], "Seven words or fewer, gone within 2.5 seconds.", "The opening needs 1 to 7 words and 2.5 seconds at most."),
    row("reading", "Captions can be read", list((s) => words(s.caption) / WORDS_PER_SECOND > s.seconds + 0.001), "Every caption stays long enough.", "Caption is gone before it can be read."),
    row("drag", "Nothing drags", list((s) => s.seconds > MAX_SHOT + 0.001), `No shot runs past ${MAX_SHOT} seconds.`, `Longer than ${MAX_SHOT} seconds.`),
    row("beat", "Cuts on the beat", off, `Every cut falls on a beat at ${brief.bpm} BPM.`, "A cut falls between beats at the end of these."),
    { id: "length", label: "Runs to length", ok: !long, note: long ? `${total(board).toFixed(1)}s, the brief asks for ${brief.seconds}s.` : `${brief.seconds} seconds, as asked.` },
    row("cta", "Ends with one ask", shots.length && shots.at(-1).role === "cta" && words(shots.at(-1).caption) ? [] : [shots.length], "The last shot tells the viewer what to do.", "The last shot should be the call to act."),
  ];
}

export function fixTiming(board) {
  const shots = board.shots.map((s) => ({ ...s, weight: s.seconds }));
  const seconds = allocate(shots, board.brief.seconds, board.brief.bpm);
  return withPrompts({ ...board, shots: board.shots.map((s, i) => ({ ...s, seconds: seconds[i] })) });
}

export function handoff(board) {
  const { brief } = board;
  const at = starts(board);
  const head = `# ${brief.product}: ${brief.message}\n\n${total(board)}s, ${brief.shape}, ${brief.bpm} BPM. Audience: ${brief.audience}.\n`;
  return head + board.shots.map((s, i) => `\n## Shot ${i + 1}: ${s.role} (${at[i].toFixed(2)}s, ${s.seconds.toFixed(2)}s long)\n\n- Caption: ${s.caption}\n- On screen: ${s.visual}\n- Camera: ${s.move}\n- Sound: ${s.sound}\n- Image prompt: ${s.imagePrompt}\n- Video prompt: ${s.videoPrompt}\n`).join("");
}
