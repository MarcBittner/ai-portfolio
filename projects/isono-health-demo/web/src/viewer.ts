import { PLANES, SliceCache, sliceCount, type Plane } from "./slicer.js";
import { makeVolume, type Volume } from "./volume.js";

interface ViewReply {
  scan: string;
  cache_hit: boolean;
  load_ms: number;
  tier: string;
  cost_per_scan_month: number;
  volume: { seed: number; size: number };
}

interface ScanRow {
  id: string;
  clinic: string;
  status: string;
}

const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;

function sid(): string {
  let s = sessionStorage.getItem("isonoSid");
  if (!s) {
    s = Math.random().toString(36).slice(2, 12);
    sessionStorage.setItem("isonoSid", s);
  }
  return s;
}

function headers(): Record<string, string> {
  const who = (document.getElementById("who") as HTMLSelectElement | null)?.value ?? "dr.lindqvist";
  return { "X-Session": sid(), "X-User": who };
}

let vol: Volume | null = null;
let plane: Plane = "axial";
const cache = new SliceCache(96);

function paint(): void {
  if (!vol) return;
  const slider = $<HTMLInputElement>("v-slider");
  slider.max = String(sliceCount(plane, vol.n) - 1);
  const s = cache.get(vol, plane, Number(slider.value));
  const canvas = $<HTMLCanvasElement>("v-canvas");
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const img = ctx.createImageData(s.width, s.height);
  for (let i = 0; i < s.data.length; i++) {
    const v = s.data[i] ?? 0;
    img.data[i * 4] = v;
    img.data[i * 4 + 1] = v;
    img.data[i * 4 + 2] = v;
    img.data[i * 4 + 3] = 255;
  }
  canvas.width = s.width;
  canvas.height = s.height;
  ctx.putImageData(img, 0, 0);
  const label = plane === "radial" ? `${s.index} degrees` : `slice ${s.index}`;
  $("v-slice-label").textContent = `${plane}, ${label}`;
  $("v-slice-cache").textContent = `slice cache: ${cache.hits} hits, ${cache.misses} misses`;
}

async function open(): Promise<void> {
  const id = $<HTMLSelectElement>("v-scan").value;
  const out = $("v-meta");
  const res = await fetch(`/api/scans/${id}/view`, { headers: headers() });
  const body = await res.json();
  if (!res.ok) {
    out.textContent = `Access denied (${res.status}): ${body.error}. The attempt is in the audit log.`;
    out.className = "meta denied";
    $("v-stage").hidden = true;
    return;
  }
  const r = body as ViewReply;
  const t0 = performance.now();
  vol = makeVolume(r.volume.seed, r.volume.size);
  cache.clear();
  const built = Math.round(performance.now() - t0);
  out.className = "meta";
  out.textContent =
    `${r.scan}: ${r.cache_hit ? "cache hit" : "cache miss"}, simulated load ${r.load_ms} ms ` +
    `(this browser generated the synthetic volume in ${built} ms), storage tier ${r.tier}, ` +
    `invented cost $${r.cost_per_scan_month.toFixed(4)} per scan per month`;
  $("v-stage").hidden = false;
  paint();
}

async function fillScans(): Promise<void> {
  const res = await fetch("/api/state", { headers: headers() });
  const st = (await res.json()) as { scans: ScanRow[] };
  const sel = $<HTMLSelectElement>("v-scan");
  const keep = sel.value;
  sel.innerHTML = "";
  for (const s of st.scans.filter((x) => x.status === "indexed")) {
    const o = document.createElement("option");
    o.value = s.id;
    o.textContent = `${s.id} (${s.clinic})`;
    sel.appendChild(o);
  }
  if (keep) sel.value = keep;
}

export function init(): void {
  const planes = $("v-planes");
  for (const p of PLANES) {
    const b = document.createElement("button");
    b.className = "act plane" + (p === plane ? " on" : "");
    b.dataset.plane = p;
    b.textContent = p;
    b.addEventListener("click", () => {
      plane = p;
      $<HTMLInputElement>("v-slider").value = String(Math.floor(sliceCount(p, vol?.n ?? 48) / 2));
      planes.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
      paint();
    });
    planes.appendChild(b);
  }
  $<HTMLInputElement>("v-slider").addEventListener("input", paint);
  $("v-open").addEventListener("click", () => void open());
  document.querySelector('[data-tab="viewer"]')?.addEventListener("click", () => void fillScans());
  document.addEventListener("isono:reset", () => {
    vol = null;
    $("v-stage").hidden = true;
    $("v-meta").textContent = "";
    void fillScans();
  });
  void fillScans();
}

if (typeof document !== "undefined" && document.getElementById("v-open")) init();
