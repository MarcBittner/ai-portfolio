const $ = (id) => document.getElementById(id);
let teams = [];

const team = () => teams.find((t) => t.id === $("team").value);
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const marked = (s) => esc(s).replace(/\[(MBI|SSN|DOB|EMAIL)(:[0-9a-f]+)?\]/g, "<mark>$&</mark>");

async function post(path, body) {
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

function showTeam() {
  const t = team(), p = t.policy;
  $("policy").textContent = `Masks ${p.detect.join(", ").toUpperCase()} with ${p.replace === "token" ? "a keyed token" : "a label"}.` +
    (p.skip_fields.length ? ` Does not check: ${p.skip_fields.join(", ")}.` : "");
  $("input").value = t.sample.join("\n");
  $("output").textContent = $("summary").textContent = $("verdict").textContent = "";
  $("comments").replaceChildren();
  $("diff").hidden = true;
  $("snippet").textContent = `from phimask import MaskingFilter\n\nhandler.addFilter(MaskingFilter("${location.origin}", "${t.id}"))`;
}

$("mask").onclick = async () => {
  try {
    const r = await post("/v1/mask", { team: team().id, lines: $("input").value.split("\n") });
    const counts = Object.entries(r.masked).map(([k, n]) => `${n} ${k.toUpperCase()}`);
    $("summary").textContent = counts.length ? `Masked: ${counts.join(", ")}` : "Nothing to mask.";
    $("output").innerHTML = marked(r.lines.join("\n"));
  } catch (e) {
    $("summary").textContent = e.message;
  }
};

function proposed(change) {
  const p = structuredClone(team().policy);
  if (change === "note") p.skip_fields.push("note");
  if (change === "dob" || change === "mbi") p.detect = p.detect.filter((k) => k !== change);
  if (change === "email" && !p.detect.includes("email")) p.detect.push("email");
  if (change === "label") p.replace = "label";
  return p;
}

$("review").onclick = async () => {
  try {
    const r = await post("/v1/review", { team: team().id, proposed: proposed($("change").value) });
    const v = $("verdict");
    v.textContent = { block: "Block: do not ship this", "needs a reason": "Needs a written reason", safe: "Safe to ship" }[r.verdict];
    v.className = r.verdict.split(" ")[0];
    $("comments").replaceChildren(...r.comments.map((c) => Object.assign(document.createElement("li"), { textContent: c })));
    $("diff").hidden = !r.changes.length;
    $("diff").tBodies[0].innerHTML = r.changes
      .map((c) => `<tr><td>${c.line}</td><td>${marked(c.before)}</td><td class="${c.exposed.length ? "bad" : ""}">${marked(c.after)}${c.exposed.length ? `<br><strong>Exposes ${c.exposed.join(", ").toUpperCase()}</strong>` : ""}</td></tr>`)
      .join("");
  } catch (e) {
    $("verdict").textContent = e.message;
  }
};

fetch("/v1/teams").then((r) => r.json()).then((data) => {
  teams = data;
  $("team").replaceChildren(...teams.map((t) => new Option(t.name, t.id)));
  $("team").onchange = showTeam;
  showTeam();
});
