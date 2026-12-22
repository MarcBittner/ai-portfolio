import { createLms } from "./lms.js";

const el = (id) => document.getElementById(id);
const item = (text, cls) => Object.assign(document.createElement("li"), { textContent: text, className: cls || "" });
let sample = "";

function showRecord(lms) {
  const entries = Object.entries(lms.data);
  el("record").replaceChildren(...entries.flatMap(([key, value]) => [
    Object.assign(document.createElement("dt"), { textContent: key }),
    Object.assign(document.createElement("dd"), { textContent: value }),
  ]));
  el("calls").replaceChildren(...lms.log.slice(-60).reverse().map((line) => item(line)));
}

async function build() {
  const response = await fetch("/api/build", { method: "POST", body: el("board").value });
  const result = await response.json();
  if (!response.ok) {
    el("summary").textContent = result.error;
    return;
  }
  const failed = result.checks.filter((c) => !c.passed).length;
  el("summary").textContent = result.problems.length
    ? `Storyboard has ${result.problems.length} problem(s).`
    : failed ? `${failed} check(s) failed. Packaging is blocked.` : `All ${result.checks.length} checks passed.`;
  el("checks").replaceChildren(
    ...result.problems.map((p) => item(p, "fail")),
    ...result.checks.map((c) => item(`${c.passed ? "Pass" : "Fail"} · ${c.criterion} · ${c.label}${c.passed ? "" : `: ${c.failures.join("; ")}`}`, c.passed ? "" : "fail")),
  );
  el("download").disabled = !result.ready;
  const files = result.files ?? {};
  el("files").replaceChildren(...Object.entries(files).map(([name, text]) => item(`${name} (${new Blob([text]).size} bytes)`)));
  el("manifest").textContent = files["imsmanifest.xml"] ?? "";
  delete window.API;
  delete window.API_1484_11;
  el("record").replaceChildren();
  el("calls").replaceChildren();
  if (!files["index.html"]) {
    el("course").srcdoc = "";
    return;
  }
  const v2004 = result.module.standard === "2004";
  const lms = createLms(v2004, showRecord);
  window[v2004 ? "API_1484_11" : "API"] = lms.api;
  el("course").srcdoc = files["index.html"];
}

async function download() {
  const response = await fetch("/api/package", { method: "POST", body: el("board").value });
  if (!response.ok) return build();
  const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(await response.blob()), download: "module-scorm.zip" });
  link.click();
  URL.revokeObjectURL(link.href);
}

el("build").addEventListener("click", build);
el("download").addEventListener("click", download);
el("break").addEventListener("click", () => {
  el("board").value = el("board").value.replace(/^(image:\s*\w+)\s*\|.*$/m, "$1").replace(/^accent:.*$/m, "accent: #9fd3b4");
  build();
});
el("reset").addEventListener("click", () => {
  el("board").value = sample;
  build();
});
sample = await (await fetch("/sample.txt")).text();
el("board").value = sample;
