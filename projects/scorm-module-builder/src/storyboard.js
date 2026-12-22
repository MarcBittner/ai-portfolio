export const GRAPHICS = ["field", "records", "inspection", "label"];

const DEFAULTS = { title: "", standard: "1.2", pass: 80, text: "#14261c", background: "#ffffff", accent: "#1d6b43" };

export function parseStoryboard(source) {
  const module = { ...DEFAULTS, slides: [], questions: [] };
  const problems = [];
  let block = null;
  String(source).split(/\r?\n/).forEach((raw, index) => {
    const line = raw.trim();
    if (!line) return;
    const fail = (message) => problems.push(`line ${index + 1}: ${message}`);
    let m;
    if ((m = line.match(/^##\s*slide:\s*(.*)$/i))) {
      block = { title: m[1], points: [], narration: "", image: "", alt: "" };
      module.slides.push(block);
    } else if ((m = line.match(/^##\s*question:\s*(.*)$/i))) {
      block = { prompt: m[1], options: [], answer: -1, feedback: "" };
      module.questions.push(block);
    } else if ((m = line.match(/^#\s+(.*)$/))) {
      module.title = m[1];
    } else if (block?.options && (m = line.match(/^([*-])\s+(.*)$/))) {
      if (m[1] === "*") block.answer = block.options.length;
      block.options.push(m[2]);
    } else if (block?.points && (m = line.match(/^-\s+(.*)$/))) {
      block.points.push(m[1]);
    } else if ((m = line.match(/^(\w+):\s*(.*)$/))) {
      const [, key, value] = m;
      const name = key.toLowerCase();
      if (!block && name === "standard") module.standard = value;
      else if (!block && name === "pass") module.pass = Number(value);
      else if (!block && ["text", "background", "accent"].includes(name)) module[name] = value;
      else if (block?.points && name === "narration") block.narration = value;
      else if (block?.points && name === "image") {
        const [image, ...alt] = value.split("|");
        block.image = image.trim();
        block.alt = alt.join("|").trim();
      } else if (block?.options && name === "feedback") block.feedback = value;
      else fail(`"${key}" is not used here`);
    } else fail(`cannot read "${line.slice(0, 40)}"`);
  });
  if (!["1.2", "2004"].includes(module.standard)) problems.push('standard must be "1.2" or "2004"');
  if (!(module.pass >= 0 && module.pass <= 100)) problems.push("pass must be a number from 0 to 100");
  if (!module.slides.length) problems.push("add at least one slide");
  module.slides.forEach((s, i) => {
    if (s.image && !GRAPHICS.includes(s.image)) problems.push(`slide ${i + 1}: image must be one of ${GRAPHICS.join(", ")}`);
  });
  module.questions.forEach((q, i) => {
    if (q.options.length < 2 || q.answer < 0) problems.push(`question ${i + 1}: needs two or more options and one marked *`);
  });
  return { module, problems };
}

const WORDS_PER_SECOND = 2.5;

export function cues(narration) {
  let start = 0;
  return (narration.match(/[^.!?]+[.!?]*/g) ?? [])
    .map((s) => s.trim())
    .filter(Boolean)
    .map((text) => {
      const length = Math.max(1.5, text.split(/\s+/).length / WORDS_PER_SECOND);
      const cue = { start, end: start + length, text };
      start = cue.end;
      return cue;
    });
}

const stamp = (seconds) => new Date(Math.round(seconds * 1000)).toISOString().slice(11, 23);

export function toVtt(narration) {
  return "WEBVTT\n\n" + cues(narration).map((c, i) => `${i + 1}\n${stamp(c.start)} --> ${stamp(c.end)}\n${c.text}\n`).join("\n");
}
