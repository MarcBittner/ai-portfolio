"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { TourPath } from "@/lib/tours";
import { portalOf } from "@/lib/nav";
import { act } from "./Act";
import { setUi } from "./Shell";

export function stepHref(p: TourPath, n: number) {
  const s = p.steps[n];
  return `${s.path}${s.path.includes("?") ? "&" : "?"}tour=${p.key}&step=${n + 1}`;
}
/** Starts a path: sets the sport, players and law it needs, then opens its first screen. */
export function StartPath({ path, className, children }: { path: TourPath; className?: string; children: React.ReactNode }) {
  const router = useRouter();
  return <button type="button" className={className} onClick={() => { if (path.set) setUi(path.set); router.push(stepHref(path, 0)); router.refresh(); }}>{children}</button>;
}
/** Moves inside a path. A step may need the law or another switch on, so it turns that by itself. */
export function StepLink({ path, n, className, children }: { path: TourPath; n: number; className: string; children: React.ReactNode }) {
  const router = useRouter();
  return <button type="button" className={className} onClick={async () => { const { set, act: does } = path.steps[n]; if (set) setUi(set); if (does) await act(does.op, does.input).catch(() => null); router.push(stepHref(path, n), { scroll: false }); if (set || does) router.refresh(); }}>{children}</button>;
}
export function Tour({ paths }: { paths: TourPath[] }) {
  const sp = useSearchParams(), at = usePathname(), router = useRouter();
  const [menu, setMenu] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const path = paths.find((p) => p.key === sp.get("tour"));
  const n = path ? Math.min(Math.max(1, Number(sp.get("step")) || 1), path.steps.length) - 1 : 0;
  const step = path?.steps[n];
  useEffect(() => setMenu(false), [at, path?.key]);
  useEffect(() => {
    if (!step) return;
    let el: Element | null = null, tries = 0;
    const find = () => {
      const now = document.querySelector(`[data-tour="${step.target}"]`);
      if (now && now !== el) {
        el?.removeAttribute("data-tour-on"); el = now; el.setAttribute("data-tour-on", "true");
        const r = el.getBoundingClientRect(), quiet = matchMedia("(prefers-reduced-motion: reduce)").matches;
        window.scrollTo({ top: window.scrollY + r.top - (document.querySelector("header")?.offsetHeight ?? 110) - 52, behavior: quiet ? "auto" : "smooth" });
      }
      if (++tries > 40) clearInterval(timer);
    };
    const timer = setInterval(find, 250); find(); box.current?.focus({ preventScroll: true });
    return () => { clearInterval(timer); el?.removeAttribute("data-tour-on"); };
  }, [step, at]);
  useEffect(() => { const f = () => setMenu((m) => !m); addEventListener("fh-paths", f); return () => removeEventListener("fh-paths", f); }, []);
  const portal = portalOf(at);
  if (!path || !step) {
    if (!portal) return null;
    const mine = [...paths].sort((a, b) => Number(b.portal === portal) - Number(a.portal === portal));
    if (!menu) return null;
    return (
      <div className="fixed inset-0 z-50" onClick={() => setMenu(false)}>
        <div className="absolute right-4 top-[62px] w-[min(380px,calc(100vw-32px))] rounded-lg border border-line bg-card p-2 shadow-pop" role="dialog" aria-label="Guided paths" onClick={(e) => e.stopPropagation()}>
          <p className="px-3 pb-1 pt-2 text-[13.5px] text-muted">Pick a situation. Leave it at any step, you stay where you are.</p>
          {mine.map((p) => <StartPath key={p.key} path={p} className="block w-full rounded-md px-3 py-2 text-left hover:bg-soft"><b className="block font-display text-[15px] text-deep">{p.name}</b><span className="text-[13.5px] text-muted">{p.who}, {p.steps.length} steps</span></StartPath>)}
        </div>
      </div>
    );
  }
  const leave = () => { const u = new URLSearchParams(sp.toString()); u.delete("tour"); u.delete("step"); router.replace(`${at}${u.size ? `?${u}` : ""}`, { scroll: false }); };
  const next = paths[(paths.findIndex((p) => p.key === path.key) + 1) % paths.length];
  return (
    <div ref={box} tabIndex={-1} role="dialog" aria-label={`${path.name}, step ${n + 1} of ${path.steps.length}`} className="fixed inset-x-0 bottom-0 z-50 border-t-4 border-flag bg-deep p-4 text-white shadow-pop outline-none md:inset-x-auto md:bottom-5 md:right-5 md:w-[420px] md:rounded-lg md:border-t-[5px] md:p-5">
      <div className="flex items-center justify-between gap-3 text-[13px] text-white/70"><span>{path.name}</span><span className="num whitespace-nowrap">Step {n + 1} of {path.steps.length}</span></div>
      <h2 className="mt-1.5 !text-white">{step.title}</h2>
      <p className="mt-2 text-[14.5px] leading-snug text-white/90"><b className="text-flag">The problem. </b>{step.problem}</p>
      <p className="mt-1.5 text-[14.5px] leading-snug text-white/90"><b className="text-flag">Why it works this way. </b>{step.why}</p>
      <div className="mt-3.5 flex items-center gap-2">
        {n > 0 ? <StepLink path={path} n={n - 1} className="btn btn-sm border border-white/30 bg-transparent">Back</StepLink> : null}
        {n + 1 < path.steps.length ? <StepLink path={path} n={n + 1} className="btn btn-sm btn-flag">{step.next ?? "Next"}</StepLink> : <StartPath path={next} className="btn btn-sm btn-flag">Next path: {next.name}</StartPath>}
        <button type="button" onClick={leave} className="ml-auto min-h-[34px] whitespace-nowrap text-[13.5px] text-white/80 underline underline-offset-2 hover:text-white">Look around here</button>
      </div>
    </div>
  );
}
