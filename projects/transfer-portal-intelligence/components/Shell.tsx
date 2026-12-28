"use client";
import Link from "@/components/Link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { act } from "./Act";
import { Wordmark } from "./Logo";
import { NAV, PORTALS, forcedSample, portalOf } from "@/lib/nav";

export interface ShellUi { sport: "football" | "basketball"; world: "real" | "sample"; law: "unsigned" | "signed"; program: string; day: number; date: string; last: number; realAsOf: string }

export function setUi(patch: Partial<Record<"sport" | "world" | "law" | "program", string>>) {
  const now = new URLSearchParams(decodeURIComponent(document.cookie.split("; ").find((c) => c.startsWith("fh_ui="))?.slice(6) ?? ""));
  for (const [k, v] of Object.entries(patch)) now.set(k, v);
  document.cookie = `fh_ui=${encodeURIComponent(now.toString())}; path=/; max-age=21600; samesite=lax`;
}
function Toggle({ label, value, options, onPick }: { label: string; value: string; options: [string, string][]; onPick: (v: string) => void }) {
  return <div className="seg" role="group" aria-label={label}>{options.map(([k, t]) => <button key={k} type="button" aria-pressed={k === value} onClick={() => k !== value && onPick(k)}>{t}</button>)}</div>;
}
export function Shell({ ui, children }: { ui: ShellUi; children: ReactNode }) {
  const path = usePathname(), router = useRouter();
  const [open, setOpen] = useState(false), [busy, setBusy] = useState(false);
  const portal = portalOf(path), forced = forcedSample(path), world = forced ? "sample" : ui.world;
  useEffect(() => setOpen(false), [path]);
  const change = (p: Parameters<typeof setUi>[0], to?: string) => { setUi(p); if (to) router.push(to); router.refresh(); };
  const run = async (op: string, to?: string) => { setBusy(true); await act(op); if (to) router.push(to); router.refresh(); setBusy(false); };
  const onReal = /^\/players\/(fb|mb)-/.test(path);
  const items = portal ? NAV[portal] : [];
  const active = (h: string) => path === h || (h !== `/${portal}` && path.startsWith(h + "/"));
  // A day goes by in the invented season only, so the button takes a coach who is looking at real players over to it.
  const advance = () => { if (portal === "coach" && !forced && ui.world === "real") setUi({ world: "sample" }); void run("day.advance", portal === "coach" && !path.startsWith("/players") && !path.startsWith("/coach/review") ? "/coach/feed" : portal ? undefined : "/coach/feed"); };

  const paths = () => dispatchEvent(new Event("fh-paths"));

  const clock = (
    <div className="rounded-lg bg-white/[.07] p-3.5 text-[13.5px] text-white/80" data-tour="clock">
      <div className="flex items-baseline justify-between"><b className="font-display text-[15px] text-white">Invented season</b><span className="num">Day {ui.day}</span></div>
      <div className="clock mt-0.5"><span>{ui.date}</span></div>
      {portal === "coach" && !forced && ui.world === "real" ? <p className="mt-1 text-[12.5px] leading-snug text-white/65">Moves the invented players only.</p> : null}
      <button type="button" disabled={busy || ui.day >= ui.last} onClick={advance} className="btn btn-flag btn-sm mt-2.5 w-full">{busy ? "One moment" : "Advance one day"}</button>
      <button type="button" disabled={busy} onClick={() => { setUi({ law: "unsigned" }); void run("all.reset"); }} className="mt-1.5 w-full py-1 text-[13px] text-white/70 underline underline-offset-2 hover:text-white">Start over</button>
    </div>
  );
  const law = (
    <div className="rounded-lg border border-white/15 p-3.5 text-[13.5px] text-white/80" data-tour="law">
      <b className="font-display text-[15px] text-white">New transfer law</b>
      <button type="button" role="switch" aria-checked={ui.law === "signed"} onClick={() => change({ law: ui.law === "signed" ? "unsigned" : "signed" })} className="mt-2 flex w-full items-center gap-2.5 text-left">
        <span className={`relative h-[24px] w-[44px] shrink-0 rounded-full transition-colors ${ui.law === "signed" ? "bg-flag" : "bg-white/25"}`}><span className={`absolute top-[3px] h-[18px] w-[18px] rounded-full bg-white transition-[left] ${ui.law === "signed" ? "left-[23px]" : "left-[3px]"}`} /></span>
        <span className="text-white">{ui.law === "signed" ? "Shown as signed" : "Not signed yet"}</span>
      </button>
      <p className="mt-1.5 text-[12.5px] leading-snug text-white/65">Turn it on to see which facts change on the day it is signed.</p>
    </div>
  );
  const nav = (
    <nav aria-label="Screens" className="flex flex-col gap-0.5">
      {items.map((i, n) => (
        <div key={i.href}>
          {i.group && items[n - 1]?.group !== i.group ? <div className="px-3 pb-0.5 pt-2 text-[12.5px] font-semibold text-white/50">{i.group}</div> : null}
          <Link href={i.href} aria-current={active(i.href) ? "page" : undefined} className={`block rounded-md px-3 py-[5px] text-[14.5px] font-medium no-underline ${active(i.href) ? "bg-white/[.13] text-white shadow-[inset_3px_0_0_#f5c02e]" : "text-white/75 hover:bg-white/[.07] hover:text-white"}`}>{i.label}</Link>
        </div>
      ))}
    </nav>
  );
  const switches = (
    <>
      <Toggle label="Sport" value={ui.sport} options={[["football", "Football"], ["basketball", "Basketball"]]} onPick={(v) => change({ sport: v }, path.startsWith("/players/") || path.startsWith("/coach/teams/") ? "/coach/search" : undefined)} />
      {portal === "coach" ? (forced
        ? <span className="badge b-sample min-h-[34px] px-3">Invented players only</span>
        : <Toggle label="Which players" value={path.startsWith("/players/") ? (/^\/players\/(fb|mb)-/.test(path) ? "real" : "sample") : world} options={[["real", "Real players"], ["sample", "Invented players"]]} onPick={(v) => change({ world: v }, path.startsWith("/players/") || path.startsWith("/coach/teams/") ? "/coach/search" : undefined)} />) : portal ? <span className={`badge min-h-[34px] px-3 ${path.startsWith("/agency/needs") ? "" : "b-sample"}`}>{path.startsWith("/agency/needs") ? "Real teams, public facts" : "Invented players only"}</span> : null}
    </>
  );
  if (!portal) return <div data-sport={ui.sport} className="min-h-screen">{children}</div>;
  return (
    <div data-sport={ui.sport} className="min-h-screen lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      <aside className="sticky top-0 hidden h-screen flex-col gap-3 overflow-y-auto bg-deep p-4 lg:flex">
        <Link href="/" className="px-1 pt-1 no-underline" aria-label="Firsthand, choose who you are"><Wordmark /></Link>
        {nav}
        <div className="mt-auto flex flex-col gap-3 pt-2">{law}{onReal ? null : clock}</div>
      </aside>
      <div className="min-w-0">
        <header className="sticky top-0 z-30 border-b border-line bg-card/95 backdrop-blur">
          <div className="flex items-center gap-3 bg-deep px-4 py-2.5 lg:hidden">
            <Link href="/" className="no-underline" aria-label="Firsthand, choose who you are"><Wordmark /></Link>
            <button type="button" className="btn btn-flag btn-sm ml-auto !px-2.5 md:hidden" onClick={() => { setOpen(false); paths(); }}>Show me around</button>
            <button type="button" className="btn btn-sm border border-white/30 bg-transparent !px-2.5 md:ml-auto" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Close" : "Menu"}</button>
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2 md:px-6">
            <nav aria-label="Who you are" className="-mb-px flex max-w-full gap-1 overflow-x-auto" data-tour="portals">
              {PORTALS.map((p) => <Link key={p.key} href={p.home} aria-current={portal === p.key ? "page" : undefined} className={`whitespace-nowrap rounded-md px-3 py-2 text-[14.5px] font-semibold no-underline ${portal === p.key ? "bg-accentsoft text-ink" : "text-muted hover:text-ink"}`}><span className="hidden md:inline">{p.label}</span><span className="md:hidden">{p.short}</span></Link>)}
            </nav>
            <div className="ml-auto hidden flex-wrap items-center gap-2.5 md:flex">{switches}<button type="button" className="btn btn-flag btn-sm !min-h-[42px]" onClick={paths}>Show me around</button></div>
          </div>
        </header>
        {open ? <div className="fixed inset-x-0 bottom-0 top-[54px] z-40 flex flex-col gap-4 overflow-y-auto bg-deep p-4 lg:hidden">{nav}<div className="flex flex-col items-start gap-2.5 md:hidden">{switches}</div>{law}{onReal ? null : clock}</div> : null}
        <main className="mx-auto w-full max-w-page px-4 py-6 md:px-8 md:py-8">{children}</main>
      </div>
    </div>
  );
}
