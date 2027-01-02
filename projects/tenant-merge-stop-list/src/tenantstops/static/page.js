const $ = (id) => document.getElementById(id);
const make = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
let setup, shown, approved = false;

async function fetchJson(url, options) {
  const res = await fetch(url, options);
  return { status: res.status, body: await res.json() };
}

function items(id, list, empty) {
  $(id).replaceChildren(...(list.length ? list : [empty]).map((t) => (t instanceof Node ? t : make("li", t))));
}

function openRef(ref) {
  $("files-fold").open = true;
  document.querySelectorAll("pre span.hit").forEach((s) => s.classList.remove("hit"));
  const pre = document.querySelector(`pre[data-file="${ref.file}"]`);
  pre.parentElement.open = true;
  const lines = pre.children;
  for (let n = ref.from; n <= ref.to; n++) lines[n - 1].classList.add("hit");
  pre.scrollIntoView({ block: "center" });
  pre.scrollTop = lines[ref.from - 1].offsetTop - pre.offsetTop - 10;
}

function stopItem(s) {
  const li = make("li", undefined, s.unlisted ? "unlisted" : "");
  if (s.unlisted) li.append(make("span", "A server that stands in no list", "tag"));
  li.append(make("div", s.what, "what"), make("div", s.who, "who"));
  if (s.evidence) li.append(make("p", s.evidence, "small"));
  const more = make("details");
  more.append(make("summary", "The repair"), make("p", s.repair), make("p", `Check: ${s.check}`));
  for (const ref of s.files) {
    const b = make("button", `${ref.file}, lines ${ref.from} to ${ref.to}`, "ref");
    b.type = "button";
    b.onclick = () => openRef(ref);
    more.append(b);
  }
  li.append(more);
  return li;
}

function fileBlock(f, i) {
  const box = make("details");
  box.open = i === 0;
  const pre = make("pre");
  pre.dataset.file = f.name;
  pre.append(...f.text.replace(/\n$/, "").split("\n").map((l) => make("span", l)));
  box.append(make("summary", f.name), pre);
  return box;
}

function buttonState() {
  const stale = !shown || $("first").value !== shown.first;
  $("stale").hidden = !stale || !shown;
  const why = stale ? "Press “Show what stops” first." : shown.refusal ? "Not offered: this Saturday is refused." : "";
  $("approve").disabled = !!why || approved;
  if (!approved) $("approval").textContent = why;
}

function render(data) {
  shown = data;
  approved = false;
  $("refusal").hidden = !data.refusal;
  $("refusal").textContent = data.refusal;
  $("headline").textContent = data.headline;
  $("compare").hidden = !data.compare;
  $("compare").textContent = data.compare;
  $("compare-means").hidden = !data.compare;
  $("order").textContent = "Order: " + data.order.map((o) => `${o.name} ${o.date}`).join(" → ");
  $("stops").replaceChildren(...data.stops.map(stopItem));
  $("count").textContent = data.count;
  $("plan-title").textContent = `The plan for Saturday, ${data.saturday}`;
  $("plan").replaceChildren(...data.plan.flatMap((p) => [make("dt", p.when), make("dd", p.text)]));
  $("files").replaceChildren(...data.files.map(fileBlock));
  $("total").textContent = `${data.name}: $${data.inside.total.toLocaleString("en-US")} a month.`;
  $("inside").replaceChildren(...data.inside.services.map((s) => {
    const tr = make("tr");
    tr.append(...[s.name, s.owner, s.signs_in.join(", ") || "nobody", s.needs.join(", ") || "nothing listed",
      s.cost ? `$${s.cost}` : "not billed"].map((t) => make("td", t)));
    return tr;
  }));
  items("again", data.again, "Nothing beyond the rights already on the list.");
  items("unknown", data.unknown, "Nothing of an unknown kind in this account.");
  $("unknown-fold").open = data.unknown.length > 0;
  items("left", data.left_out.map((l) => `${l.what}: ${l.why}.`), "Nothing was left out.");
  buttonState();
}

async function load(first) {
  $("go").disabled = true;
  try {
    const { status, body } = await fetchJson(`/api/show?first=${encodeURIComponent(first)}`);
    if (status !== 200) throw new Error();
    render(body);
  } catch {
    $("headline").textContent = "The list could not be loaded. Press “Show what stops” again.";
  }
  $("go").disabled = false;
}

const tourSteps = [
  ["first", "Staff tools is the smallest and cheapest account, so many teams would start there. Others lean on it. The list shows who.", "stafftools"],
  ["stops", "On top: a server that no list names. Two logs show it. Nobody would see it fail until the next first of the month.", "stafftools"],
  ["result", "Another choice, by the same code: Reports moves few things, but its Saturday is refused. Read why.", "reports"],
  ["files-fold", "Back to Staff tools. Each repair points at lines in these files. Approval belongs to this exact list.", "stafftools"],
];
let step = -1;

async function tour(n) {
  document.querySelectorAll(".lit").forEach((el) => el.classList.remove("lit"));
  step = n;
  $("tour").hidden = n < 0 || n >= tourSteps.length;
  if ($("tour").hidden) return;
  const [id, text, first] = tourSteps[n];
  if (shown.first !== first) {
    $("first").value = first;
    await load(first);
  }
  if (id === "files-fold") $(id).open = true;
  const target = id === "first" ? $("ask") : id === "stops" ? $("stops").firstElementChild : $(id);
  target.classList.add("lit");
  target.scrollIntoView({ block: "start" });
  $("tour-text").textContent = `${n + 1} of ${tourSteps.length}. ${text}`;
  $("tour-next").textContent = n === tourSteps.length - 1 ? "Close tour" : "Next";
}

$("go").onclick = () => load($("first").value);
$("first").onchange = () => {
  approved = false;
  buttonState();
};
$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
$("reset").onclick = async () => {
  await tour(-1);
  $("first").value = setup.start;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  await load(setup.start);
  window.scrollTo(0, 0);
};
$("approve").onclick = async () => {
  $("approve").disabled = true;
  const { status, body } = await fetchJson("/api/approve", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ first: shown.first, fingerprint: shown.fingerprint }),
  });
  if (status === 409) render(body.result);
  approved = status === 200;
  $("approve").disabled = approved;
  $("approval").textContent = typeof body.detail === "string" ? body.detail : "The approval was not accepted.";
};

(async () => {
  setup = (await fetchJson("/api/start")).body;
  $("first").replaceChildren(...setup.accounts.map((a) => new Option(a.name, a.key)));
  $("first").value = setup.start;
  const c = setup.checked;
  $("checked").textContent = "Checked with Terraform's own validate and a simulated provider; never run against Azure. " +
    `The Ansible play passed Ansible's syntax check only; the workflow file was only read as YAML. Checked ${c.date}: ` +
    `${c.terraform}, azurerm ${c.providers.azurerm}, azuread ${c.providers.azuread}, ${c.ansible.replace("ansible-playbook [", "ansible ").replace("]", "")}.`;
  items("rules", setup.rules.map((r) => {
    const li = make("li", r.text + " ");
    const a = make("a", "source");
    a.href = r.source;
    li.append(a);
    return li;
  }), "");
  await load(setup.start);
})();
