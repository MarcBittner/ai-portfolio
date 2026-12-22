const el = (tag, attrs = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), attrs);
  node.append(...kids);
  return node;
};

function figure(src, alt, caption, chosen) {
  return el("figure", { className: chosen ? "chosen" : "" }, el("img", { src, alt, loading: "lazy" }), el("figcaption", {}, ...caption));
}

function show(asset) {
  const box = document.getElementById("asset");
  const chosen = asset.candidates.find((c) => c.chosen);
  const parts = [el("h3", { textContent: asset.name }), el("p", {}, "Prompt of the chosen candidate: ", el("code", { textContent: chosen.prompt }))];
  parts.push(el("h4", { textContent: "In the engine: stages after picking" }));
  parts.push(el("div", { className: "stages" }, ...asset.stages.map(([label, src]) => figure(src, `${asset.name}: ${label}`, [label]))));
  if (asset.mesh) {
    const m = asset.mesh;
    const lods = m.lods.map((l, i) => `LOD${i} ${l.triangles.toLocaleString()} triangles, ${l.texture}px`).join("; ");
    parts.push(el("p", { textContent: `Raw: ${m.raw_triangles.toLocaleString()} triangles in ${m.raw_parts} part(s), ${m.dropped_parts} dropped. Budget ${m.budget.toLocaleString()}. ${lods}. Watertight after reduction: ${m.lod0_watertight ? "yes" : "no"}.` }));
  }
  parts.push(el("h4", { textContent: `All ${asset.candidates.length} candidates` }));
  parts.push(el("div", { className: "grid" }, ...asset.candidates.map((c) => {
    const facts = `seed ${c.seed}, ${c.wrap ? "edges wrapped, " : ""}${c.seam === undefined ? "" : `seam ${c.seam}, `}${c.seconds}s`;
    const fig = figure(c.image, `${asset.name}, seed ${c.seed}`, [c.verdict, el("small", { textContent: facts })], c.chosen);
    fig.title = c.prompt;
    return fig;
  })));
  box.replaceChildren(...parts);
}

fetch("api/pipeline").then((r) => r.json()).then((data) => {
  document.getElementById("note").textContent = data.note;
  const tabs = document.getElementById("tabs");
  data.assets.forEach((asset, i) => {
    const tab = el("button", { type: "button", role: "tab", textContent: asset.name });
    tab.addEventListener("click", () => {
      tabs.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", String(b === tab)));
      show(asset);
    });
    tab.setAttribute("aria-selected", String(i === 0));
    tabs.append(tab);
  });
  show(data.assets[0]);
  for (const s of data.sounds) {
    const row = el("tr", { className: s.chosen ? "chosen" : "" }, ...[s.asset, s.seed, s.peak, s.lead, s.verdict].map((v) => el("td", { textContent: v })));
    document.getElementById("sounds").append(row);
  }
  for (const s of data.sounds.filter((x) => x.chosen)) {
    const play = el("button", { type: "button", textContent: `Play ${s.asset}` });
    const audio = new Audio(`sound/${s.asset}.wav`);
    play.addEventListener("click", () => { audio.currentTime = 0; audio.play(); });
    document.getElementById("players").append(play, " ");
  }
  for (const f of data.feedback) {
    document.getElementById("notes").append(el("div", { className: "fb" }, el("b", { textContent: f.model }), el("p", { textContent: `Seen: ${f.saw}` }), el("p", { textContent: `Ask: ${f.ask}` })));
  }
  for (const m of data.models) {
    document.getElementById("models").append(el("li", { textContent: `${m.step}: ${m.name}, ${m.licence}` }));
  }
});
