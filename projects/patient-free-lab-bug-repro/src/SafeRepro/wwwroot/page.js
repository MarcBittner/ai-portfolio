"use strict";
// The page works without this script. With it, a click does not jump to the top. Each step is an entry in the
// history of this tab, so that Back leads to the step before and a reload keeps the step.
const FIRST = [["ticket", "long-name"], ["step", "open"]];
let turn = 0;

async function show(fields, isNew) {
  const mine = ++turn;
  document.body.classList.add("busy");
  let next = null;
  try {
    const r = await fetch("/", { method: "POST", body: new URLSearchParams(fields), signal: AbortSignal.timeout(40000) });
    next = new DOMParser().parseFromString(await r.text(), "text/html");
  } catch {
    // Said below, together with an answer that is no page.
  }
  if (mine !== turn) return;
  document.body.classList.remove("busy");
  const main = next?.getElementById("main");
  if (!main) {
    const why = next?.querySelector(".box p")?.textContent ?? "The server did not answer.";
    const box = document.createElement("div");
    box.className = "box bad";
    box.append(Object.assign(document.createElement("strong"), { textContent: "That did not work" }),
      Object.assign(document.createElement("p"), { textContent: why + " Press the button again." }));
    document.querySelector(".failed")?.remove();
    box.classList.add("failed");
    document.querySelector("main .agent h2").after(box);
    box.scrollIntoView({ block: "center" });
    return;
  }
  document.getElementById("main").replaceWith(main);
  document.querySelector("nav").replaceWith(next.querySelector("nav"));
  offerCopy();
  if (isNew) history.pushState(fields, "");
  const box = main.querySelector(".agent .box");
  if (box && matchMedia("(max-width: 860px)").matches) box.scrollIntoView({ block: "start" });
  else if (box && box.getBoundingClientRect().top < 0) scrollTo({ top: 0 });
}

function offerCopy() {
  const button = document.querySelector(".copy");
  if (button && navigator.clipboard) button.hidden = false;
}
offerCopy();

document.addEventListener("click", async (e) => {
  if (!e.target.matches(".copy")) return;
  try {
    await navigator.clipboard.writeText(document.querySelector(".pack").textContent);
    e.target.textContent = "Copied";
  } catch {
    e.target.textContent = "Copying was refused. Select the text below.";
  }
});

document.addEventListener("submit", (e) => {
  if (e.target.method !== "post") return;
  e.preventDefault();
  show([...new FormData(e.target, e.submitter)], true);
});

addEventListener("popstate", (e) => show(e.state ?? FIRST, false));
if (history.state) show(history.state, false);
