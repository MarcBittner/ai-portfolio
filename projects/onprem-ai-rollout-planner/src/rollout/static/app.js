const $ = (id) => document.getElementById(id);
const form = $("s-form");
let sample;

function fill(values) {
  for (const field of form.elements) {
    if (!field.name) continue;
    const value = values[field.name];
    if (field.type === "checkbox") field.checked = !!value;
    else field.value = value ?? "";
  }
}

function answers() {
  const body = {};
  for (const field of form.elements) {
    if (!field.name) continue;
    if (field.type === "checkbox") body[field.name] = field.checked;
    else if (field.type === "number") {
      if (field.value !== "") body[field.name] = Number(field.value);
    } else body[field.name] = field.value;
  }
  return body;
}

function list(id, items, empty) {
  $(id).replaceChildren(...(items.length ? items : [empty]).map((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    return li;
  }));
}

function render(plan) {
  const s = plan.sizing;
  const stats = s ? [[s.gpus, "GPUs"], [s.gpu_nodes, "GPU nodes"], [s.replicas, "model replicas"], [s.control_plane_nodes, "control nodes"], [s.storage_gb, "GB storage"]] : [];
  $("stats").replaceChildren(...stats.map(([value, label]) => {
    const box = document.createElement("div");
    const b = document.createElement("b");
    b.textContent = value;
    box.append(b, label);
    return box;
  }));
  list("working", s ? s.working : [], "No size yet. Answer the open questions or change the hardware.");
  list("questions", plan.questions, "Nothing open.");
  list("risks", plan.risks, "None found by these rules.");
  list("checks", plan.checks);
  $("manifests").textContent = plan.manifests || "Written once the size and the network answer are known.";
  $("summary").textContent = plan.summary;
  $("out").hidden = false;
}

async function build() {
  $("error").textContent = "";
  try {
    const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(answers()) });
    const json = await res.json();
    if (!res.ok) {
      $("error").textContent = json.detail;
      $("out").hidden = true;
      return false;
    }
    render(json);
    return true;
  } catch {
    $("error").textContent = "The server did not answer. Try again.";
    return false;
  }
}

const STEPS = [
  ["s-form", "These are the sample customer's answers from a discovery call: a bank with no outside network."],
  ["s-size", "The starting size, with the arithmetic shown so the customer can challenge it."],
  ["s-ask", "What the answers do not settle, and what could stop the rollout."],
  ["s-yaml", "Manifests for the proof of concept: GPU quota, no outside traffic, images from a local registry."],
  ["s-poc", "The checks that show the proof of concept worked."],
  ["s-sum", "A short note to send after the call. Now clear the answers, or change one, and build again."],
];
let step = 0;

function show(i) {
  step = i;
  $("coach").hidden = false;
  document.body.classList.add("touring");
  $("coach-text").textContent = `${i + 1} of ${STEPS.length}. ${STEPS[i][1]}`;
  $("coach-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  document.querySelectorAll(".focus").forEach((n) => n.classList.remove("focus"));
  $(STEPS[i][0]).classList.add("focus");
  $(STEPS[i][0]).scrollIntoView({ behavior: "smooth", block: "start" });
}

function end() {
  $("coach").hidden = true;
  document.body.classList.remove("touring");
  document.querySelectorAll(".focus").forEach((n) => n.classList.remove("focus"));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (await build()) $("s-size").scrollIntoView({ behavior: "smooth" });
});
$("tour").onclick = async () => {
  fill(sample);
  if (await build()) show(0);
};
$("blank").onclick = () => {
  end();
  fill({ ...sample, customer: "", network: "unknown", identity: "unknown", users: null, peak_percent: null, requests_per_minute: null, answer_tokens: null, documents_gb: null });
  build();
};
$("reset").onclick = () => {
  end();
  fill(sample);
  build();
};
$("coach-next").onclick = () => (step === STEPS.length - 1 ? end() : show(step + 1));
$("coach-end").onclick = end;
document.querySelectorAll("[data-copy]").forEach((button) => {
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText($(button.dataset.copy).textContent);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Select the text and copy it";
    }
  };
});

fetch("/api/sample").then((res) => res.json()).then((values) => {
  sample = values;
  fill(sample);
  build();
}).catch(() => ($("error").textContent = "The server did not answer. Reload the page."));
