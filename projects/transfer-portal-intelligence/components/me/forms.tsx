"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { act } from "../Act";

export function AddClip() {
  const router = useRouter();
  const [title, setTitle] = useState(""), [url, setUrl] = useState(""), [msg, setMsg] = useState("");
  return (
    <form className="flex flex-wrap items-end gap-3" onSubmit={async (e) => {
      e.preventDefault();
      const r = await act("me.film.add", { title, url });
      if (r.error) { setMsg(r.error); return; }
      setTitle(""); setUrl(""); setMsg("Added. It is shown to coaches."); router.refresh();
    }}>
      <label className="field flex-1 basis-[180px]">Title<input name="title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={60} /></label>
      <label className="field flex-1 basis-[220px]">Link<input name="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" maxLength={200} inputMode="url" /></label>
      <button className="btn" type="submit">Add the clip</button>
      <span className="basis-full text-[13.5px] text-muted" aria-live="polite">{msg}</span>
    </form>
  );
}
const PROMPTS = [["coach", "What a coach should know", "Two sentences on how you work. Film can't show that."], ["why", "Why I'm moving on", ""], ["looking", "What I'm looking for", ""]] as const;
export function Story({ story, claimed, entered }: { story: Record<string, string>; claimed: boolean; entered: boolean }) {
  const router = useRouter();
  const [s, setS] = useState(story), [msg, setMsg] = useState("");
  const field = ([k, label, hint]: (typeof PROMPTS)[number]) => (
    <label key={k} className="field">{label}
      <textarea name={k} rows={3} maxLength={500} placeholder={hint} value={s[k] ?? ""} onChange={(e) => { setS({ ...s, [k]: e.target.value }); setMsg(""); }} />
      {(s[k] ?? "").length > 400 ? <span className="num text-right font-normal">{(s[k] ?? "").length} of 500</span> : null}
    </label>
  );
  return (
    <form className="flex flex-col gap-4" onSubmit={async (e) => {
      e.preventDefault();
      const r = await act("me.story", s);
      setMsg(r.error ?? "Saved."); router.refresh();
    }}>
      <div><p className="mb-2 text-[14.5px]"><b className="text-pine">{claimed ? "Other programs read this now." : "Other programs read this once you claim your page."}</b> {entered ? "" : "Your school does not."}</p>{field(PROMPTS[0])}</div>
      <div className="flex flex-col gap-4 rounded-lg bg-soft p-4"><p className="text-[14.5px]"><b>{entered ? "Shown since you entered." : "Held back until you enter the portal."}</b> {entered ? "" : "Nobody reads these two before then."}</p>{PROMPTS.slice(1).map(field)}</div>
      <div className="flex items-center gap-3"><button className="btn" type="submit">Save my story</button><span className="text-[14px] text-muted" aria-live="polite">{msg}</span></div>
    </form>
  );
}
export function OtherAgency() {
  const router = useRouter();
  const [open, setOpen] = useState(false), [other, setOther] = useState(""), [msg, setMsg] = useState("");
  if (!open) return <button type="button" className="btn2" onClick={() => setOpen(true)}>Another agency says so too</button>;
  return (
    <form className="flex basis-full flex-wrap items-end gap-3" onSubmit={async (e) => {
      e.preventDefault();
      const r = await act("me.agent", { answer: "two", other });
      if (r.error) setMsg(r.error); else router.refresh();
    }}>
      <label className="field">Which agency?<input name="other" value={other} onChange={(e) => setOther(e.target.value)} placeholder="Northgate Athletes" maxLength={60} /></label>
      <button className="btn" type="submit">Report both</button>
      <span className="err text-[13px] text-bad" aria-live="polite">{msg}</span>
    </form>
  );
}
