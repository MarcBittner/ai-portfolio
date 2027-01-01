import { jsonLd } from "./jsonld";
import type { Market } from "./compare";
import { SCENES, type Shape } from "./story";

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");

export const PARTS = ["front", "speaker", "dial", "board", "battery", "back"] as const;

export function still(scene: string, shape: Shape, market: Market): string {
  const suffix = scene === "home" ? `-${market.lang!.slice(0, 2)}` : "";
  return `/stills/${scene}${suffix}-${shape}.webp`;
}

export function head(m: Market): string {
  return `<title>${esc(m.title!)}</title>
<meta name="description" content="${esc(m.description!)}">
<link rel="alternate" hreflang="en-US" href="/">
<link rel="alternate" hreflang="de-DE" href="/de/">
<script type="application/ld+json" id="ld">${JSON.stringify(jsonLd(m))}</script>
<link rel="preload" as="image" href="${still("whole", "wide", m)}" media="(orientation: landscape)" fetchpriority="high">
<link rel="preload" as="image" href="${still("whole", "mid", m)}" media="(orientation: portrait) and (min-aspect-ratio: 601/1000)" fetchpriority="high">
<link rel="preload" as="image" href="${still("whole", "tall", m)}" media="(max-aspect-ratio: 3/5)" fetchpriority="high">`;
}

export function body(m: Market): string {
  const t = (key: string, tag = "span", attrs = "") => `<${tag} data-k="${key}" ${attrs}>${esc(m[key]!)}</${tag}>`;
  const shot = (scene: string, lazy: boolean) => `<picture class="still" data-still="${scene}">
<source media="(max-aspect-ratio: 3/5)" data-shape="tall" srcset="${still(scene, "tall", m)}">
<source media="(orientation: portrait)" data-shape="mid" srcset="${still(scene, "mid", m)}">
<img src="${still(scene, "wide", m)}" alt="${esc(m[`alt.${scene}`]!)}" data-alt="alt.${scene}" width="1440" height="900"${lazy ? ' loading="lazy" decoding="async"' : ' fetchpriority="high"'}>
</picture>`;

  const hero = `<h1 class="name">Ombrel</h1>
${t("tagline", "p", 'class="lead"')}
<div class="turning">
<button type="button" class="action" id="turn" data-k="turn" disabled>${esc(m.turn!)}</button>
<div class="controls" id="controls" hidden>
<button type="button" class="quiet" id="left" data-k="turn.left">${esc(m["turn.left"]!)}</button>
<button type="button" class="quiet" id="right" data-k="turn.right">${esc(m["turn.right"]!)}</button>
<label class="slider">${t("turn.slider")}<input type="range" id="angle" min="0" max="345" step="15" value="0" aria-valuetext="${esc(m["view.front"]!)}"></label>
<output id="said" class="said" for="angle">${esc(m["view.front"]!)}</output>
${t("turn.hint", "p", 'class="hint"')}
</div>
</div>
<noscript>${t("turn.noscript", "p", 'class="hint"')}<div class="sides">${["90", "180", "270"]
    .map((a) => `<img src="${still(`whole-${a}`, "wide", m)}" alt="${esc(`${m[a === "90" ? "view.left" : a === "180" ? "view.back" : "view.right"]!}`)}" width="1440" height="900" loading="lazy">`)
    .join("")}</div></noscript>`;

  const inside = `${t("inside.title", "h2")}
${t("inside.body", "p")}
<ol class="parts">${PARTS.map((p) => `<li>${t(`part.${p}`)}</li>`).join("")}</ol>`;

  const home = `${t("home.title", "h2")}
${t("home.body", "p")}
<p class="price">${t("price", "strong")} ${t("price.note")}</p>
${t("ships", "p", 'class="ships"')}
<button type="button" class="action" id="add" data-k="bag.add" disabled>${esc(m["bag.add"]!)}</button>
<div class="bag" id="bag" role="status"></div>`;

  const copy: Record<string, string> = {
    whole: hero,
    dial: `${t("dial.title", "h2")}\n${t("dial.body", "p")}`,
    inside,
    home,
  };

  return `<div class="frame" id="frame">
<main>
<div class="rail"><div class="view" id="view"><canvas id="canvas" aria-hidden="true"></canvas><svg class="leaders" id="leaders" aria-hidden="true"></svg><div id="labels" aria-hidden="true"></div></div></div>
${SCENES.map((s, i) => `<section class="scene" id="${s}" aria-label="${s === "whole" ? "Ombrel" : esc(m[`${s}.title`]!)}">
<div class="pin">${shot(s, i > 0)}<div class="copy">${copy[s]}</div></div>
</section>`).join("\n")}
</main>
<footer>
${t("end.made", "p")}
<p id="loaded"></p>
</footer>
</div>
<aside class="bar" aria-label="Demo">
${t("bar.what", "p", 'class="what"')}
<div class="group" role="group" aria-labelledby="l-market">${t("bar.market", "span", 'id="l-market" class="label"')}
<a href="/" hreflang="en-US" data-market="us"${m.path ? "" : ' aria-current="true"'} data-k="bar.us">${esc(m["bar.us"]!)}</a>
<a href="/de/" hreflang="de-DE" data-market="de"${m.path ? ' aria-current="true"' : ""} data-k="bar.de">${esc(m["bar.de"]!)}</a></div>
<div class="group" role="group" aria-labelledby="l-screen">${t("bar.screen", "span", 'id="l-screen" class="label"')}
<button type="button" data-screen="desktop" data-k="bar.desktop" disabled>${esc(m["bar.desktop"]!)}</button>
<button type="button" data-screen="phone" data-k="bar.phone" disabled>${esc(m["bar.phone"]!)}</button></div>
<div class="group">
<button type="button" id="motion" aria-pressed="false" data-k="bar.motion" disabled>${esc(m["bar.motion"]!)}</button>
<button type="button" id="reset" data-k="bar.reset" disabled>${esc(m["bar.reset"]!)}</button></div>
<p class="why" id="why" role="status"></p>
<noscript>${t("bar.noscript", "p", 'class="why"')}</noscript>
</aside>`;
}
