"use strict";
// The page works without this script. With it, a click does not jump to the top, and a reload keeps the step.
const KEY = "patient-free-lab-bug-repro";
let turn = 0;

async function show(fields) {
  const mine = ++turn;
  document.body.classList.add("busy");
  let next = null;
  try {
    const r = await fetch("/", { method: "POST", body: new URLSearchParams(fields) });
    next = new DOMParser().parseFromString(await r.text(), "text/html");
  } catch {
    // Said below, together with an answer that is no page.
  }
  if (mine !== turn) return;
  document.body.classList.remove("busy");
  const main = next?.getElementById("main");
  if (!main) {
    const why = next?.querySelector(".box p")?.textContent ?? "The server cannot be reached.";
    const box = document.createElement("div");
    box.className = "box bad";
    box.append(Object.assign(document.createElement("strong"), { textContent: "That did not work" }),
      Object.assign(document.createElement("p"), { textContent: why + " Press the button again." }));
    document.querySelector(".failed")?.remove();
    box.classList.add("failed");
    document.querySelector("main section:last-child h2").after(box);
    box.scrollIntoView({ block: "center" });
    return;
  }
  document.getElementById("main").replaceWith(main);
  document.querySelector("nav").replaceWith(next.querySelector("nav"));
  try {
    sessionStorage.setItem(KEY, JSON.stringify(fields));
  } catch {
    // Without storage a reload starts from the first ticket.
  }
  const box = main.querySelector("section:last-child .box");
  if (box && matchMedia("(max-width: 860px)").matches) box.scrollIntoView({ block: "start" });
  else if (box && box.getBoundingClientRect().top < 0) scrollTo({ top: 0 });
}

document.addEventListener("submit", (e) => {
  if (e.target.method !== "post") return;
  e.preventDefault();
  show([...new FormData(e.target, e.submitter)]);
});

try {
  const kept = JSON.parse(sessionStorage.getItem(KEY));
  if (Array.isArray(kept)) show(kept);
} catch {
  sessionStorage.removeItem(KEY);
}
