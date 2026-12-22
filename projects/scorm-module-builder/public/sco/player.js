(() => {
  const data = JSON.parse(document.getElementById("data").textContent);
  const v2004 = data.standard === "2004";
  const el = (id) => document.getElementById(id);
  const root = document.documentElement.style;
  root.setProperty("--accent", data.accent);
  root.setProperty("--bg", data.background);
  root.setProperty("--text", data.text);
  document.body.style.color = data.text;
  document.body.style.background = data.background;

  function findApi(win) {
    const name = v2004 ? "API_1484_11" : "API";
    for (let i = 0; i < 10 && win; i += 1) {
      try {
        if (win[name]) return win[name];
      } catch {
        return null;
      }
      if (win.parent === win) break;
      win = win.parent;
    }
    return null;
  }
  const api = findApi(window) || (window.opener && findApi(window.opener));
  const call = (short, ...args) => (api ? api[v2004 ? short : "LMS" + short](...args) : "");
  const set = (key, value) => call("SetValue", key, String(value));

  call("Initialize", "");
  const keys = v2004
    ? { place: "cmi.location", status: "cmi.completion_status" }
    : { place: "cmi.core.lesson_location", status: "cmi.core.lesson_status" };
  const saved = Number(call("GetValue", keys.place)) || 0;
  const status = call("GetValue", keys.status);
  if (!status || status === "not attempted" || status === "unknown") set(keys.status, "incomplete");

  const pages = data.slides.length + (data.questions.length ? 1 : 0);
  let page = Math.min(saved, pages - 1);
  let timers = [];
  let done = false;

  const node = (tag, text, attrs = {}) => {
    const n = document.createElement(tag);
    if (text) n.textContent = text;
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    return n;
  };

  const SHAPES = {
    field: '<rect x="0" y="120" width="320" height="50" fill="#b9d8a8"/><g stroke="#2f6b35" stroke-width="10" class="in"><path d="M30 160V60M70 160V60M110 160V60M150 160V60"/></g><path d="M200 160V40" stroke="#a77b3a" stroke-width="18" class="in"/><path d="M250 160V80M290 160V80" stroke="#c9a227" stroke-width="10" class="in"/>',
    records: '<rect x="70" y="20" width="160" height="140" rx="8" fill="#355c7d" class="in"/><g fill="#f4d35e" class="in"><rect x="230" y="35" width="30" height="24"/><rect x="230" y="75" width="30" height="24"/><rect x="230" y="115" width="30" height="24"/></g>',
    inspection: '<rect x="90" y="10" width="140" height="160" rx="8" fill="#eef1ee" stroke="#444"/><g stroke="#1d6b43" stroke-width="7" fill="none" class="in"><path d="M108 48l10 10 18-20M108 92l10 10 18-20"/><circle cx="120" cy="135" r="11"/></g><path d="M150 50h60M150 94h60M150 138h60" stroke="#444" stroke-width="6"/>',
    label: '<rect x="70" y="40" width="180" height="100" rx="50" fill="#1d6b43" class="in"/><path d="M125 92l22 22 48-48" stroke="#fff" stroke-width="12" fill="none" class="in"/>',
  };

  function stop() {
    timers.forEach(clearTimeout);
    timers = [];
    window.speechSynthesis?.cancel();
  }

  function narrate(slide) {
    stop();
    slide.cues.forEach((cue) => timers.push(setTimeout(() => (el("caption").textContent = cue.text), cue.start * 1000)));
    window.speechSynthesis?.speak(new SpeechSynthesisUtterance(slide.narration));
  }

  function slideView(slide) {
    const view = [node("h1", slide.title)];
    if (slide.image) {
      const figure = node("div", "", { role: "img", "aria-label": slide.alt });
      figure.innerHTML = `<svg viewBox="0 0 320 170" aria-hidden="true">${SHAPES[slide.image]}</svg>`;
      view.push(figure);
    }
    const list = node("ul");
    slide.points.forEach((p, i) => list.append(node("li", p, { class: "in", style: `animation-delay:${i * 0.4}s` })));
    view.push(list);
    return view;
  }

  function quizView() {
    const form = node("form");
    form.append(node("h1", "Check what you learned"));
    data.questions.forEach((q, i) => {
      const set_ = node("fieldset");
      set_.append(node("legend", q.prompt));
      q.options.forEach((option, j) => {
        const label = node("label");
        label.append(node("input", "", { type: "radio", name: `q${i}`, value: j }), ` ${option}`);
        set_.append(label);
      });
      set_.append(node("p", "", { id: `f${i}` }));
      form.append(set_);
    });
    form.append(node("button", "Submit answers", { type: "submit" }), node("p", "", { id: "result", role: "status" }));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const picks = data.questions.map((_, i) => new FormData(form).get(`q${i}`));
      if (picks.includes(null)) {
        el("result").textContent = "Answer every question first.";
        return;
      }
      let right = 0;
      data.questions.forEach((q, i) => {
        const ok = Number(picks[i]) === q.answer;
        right += ok;
        el(`f${i}`).textContent = `${ok ? "Correct." : "Not quite."} ${q.feedback}`;
      });
      finish(Math.round((100 * right) / data.questions.length));
    });
    return [form];
  }

  function finish(score) {
    const passed = score >= data.pass;
    done = true;
    if (v2004) {
      set("cmi.score.min", 0);
      set("cmi.score.max", 100);
      set("cmi.score.raw", score);
      set("cmi.score.scaled", score / 100);
      set("cmi.success_status", passed ? "passed" : "failed");
      set("cmi.completion_status", "completed");
    } else {
      set("cmi.core.score.min", 0);
      set("cmi.core.score.max", 100);
      set("cmi.core.score.raw", score);
      set("cmi.core.lesson_status", passed ? "passed" : "failed");
    }
    call("Commit", "");
    el("result").textContent = `Score ${score}. ${passed ? "Passed" : `Not passed (${data.pass} needed). Change your answers and submit again`}.`;
  }

  function render() {
    stop();
    const slide = data.slides[page];
    el("stage").replaceChildren(...(slide ? slideView(slide) : quizView()));
    el("caption").textContent = slide ? slide.cues[0]?.text ?? "" : "";
    el("play").hidden = !slide;
    el("progress").textContent = `Page ${page + 1} of ${pages}`;
    el("back").disabled = page === 0;
    el("next").disabled = page === pages - 1;
    set(keys.place, page);
    if (!data.questions.length && page === pages - 1 && !done) {
      done = true;
      set(keys.status, "completed");
    }
    call("Commit", "");
  }

  el("back").addEventListener("click", () => { page -= 1; render(); el("stage").focus(); });
  el("next").addEventListener("click", () => { page += 1; render(); el("stage").focus(); });
  el("play").addEventListener("click", () => narrate(data.slides[page]));
  window.addEventListener("pagehide", () => { stop(); call(v2004 ? "Terminate" : "Finish", ""); });
  render();
})();
