"use client";
import { useEffect, useState } from "react";
import type { LessonView } from "@/pipeline/night.ts";
import type { Kind } from "@/proof/types.ts";
import type { LessonDetail, Version } from "@/server/lesson.ts";
import { Counts, LineTable } from "./report.tsx";
import { Button, Fail, StateChip, call, childName } from "./ui.tsx";

const WHY: Partial<Record<Kind, string>> = {
  voice: "The child hears one number and reads another, and cannot know which one to trust.",
  chain: "The answer is right and the line still teaches something wrong. 6 × 7 is 42, not 50. A child who copies this learns that “=” means “and then”, and that breaks later when both sides of an equation have to match.",
  choices: "A child who taps the other right choice is told that a right answer is wrong.",
  grade: "The child has not met numbers like this yet.",
  story: "The story and the sum are about different numbers.",
  unit: "Metres measure a length. An area is measured in square metres.",
  answer: "A child who works it out correctly is marked wrong.",
  equation: "The line says something false.",
  unreadable: "The rules do not guess. Until a person has read this lesson, the child gets the reserve lesson.",
};

const titleOf = (v: Version, core: boolean) =>
  v.madeBy === "writer" ? "Core written" : v.madeBy === "theme" ? "Theme layer written" : v.madeBy === "reserve" ? "Reserve lesson put in place" : `Repair ${v.try} of the ${core ? "core" : "lesson"}`;

function VersionCard({ v, before, core, first }: { v: Version; before: Version | undefined; core: boolean; first: boolean }) {
  const bad = v.report?.lines.filter((l) => l.verdict === "wrong" || l.verdict === "not_checked") ?? [];
  const old = new Map(before?.report?.lines.map((l) => [l.id, l.text]) ?? []);
  const changed = v.madeBy === "repair" ? (v.report?.lines.filter((l) => v.changed.includes(l.id)) ?? []) : [];
  const verdict = v.report?.verdict;
  return (
    <li id={first ? "mistake" : undefined} className="min-w-0 rounded-md border border-line bg-sheet p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <h4 className="font-semibold">{titleOf(v, core)}</h4>
        <span className="font-mono text-[12px] text-soft" title="Hash of the exact text">{v.hash.slice(0, 10)}</span>
      </div>
      {changed.map((l) => (
        <div key={l.id} className="mt-2 text-[15px]">
          <p className="text-[13px] text-soft">Only this line was written again ({l.label}):</p>
          {old.has(l.id) && <p className="break-words text-soft line-through">{old.get(l.id)}</p>}
          <p className="break-words font-medium">{l.text}</p>
        </div>
      ))}
      {bad.slice(0, 5).map((l) => (
        <div key={l.id} className="mt-3 text-[15px]">
          <p className="text-[13px] text-soft">{l.label}</p>
          <p className={`break-words ${l.verdict === "wrong" ? "pen" : ""}`}>{l.text}</p>
          <p className={`mt-1.5 ${l.verdict === "wrong" ? "text-pen" : "text-ask"}`}>{l.reason}</p>
        </div>
      ))}
      <p className="mt-3 border-t border-line pt-2 text-[14px]">
        {verdict ? <>Proof of the whole {core ? "core" : "lesson"}, {v.report!.counts.total} lines: <strong className={verdict === "passed" ? "text-tick" : verdict === "failed" ? "text-pen" : "text-ask"}>{verdict === "passed" ? "passed" : verdict === "failed" ? `${v.report!.counts.wrong} wrong` : "needs a person"}</strong></> : "Not proved yet"}
      </p>
    </li>
  );
}

export function LessonPanel({ view, onClose }: { view: LessonView; onClose: () => void }) {
  const [detail, setDetail] = useState<LessonDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const settled = view.readyAt !== null;
  useEffect(() => {
    let off = false;
    const load = () => call<LessonDetail>(`/api/lessons/${view.child}`).then((d) => { if (!off) { setDetail(d); setError(null); } }, (e) => { if (!off) setError(e.message); });
    void load();
    const t = settled ? undefined : setInterval(load, 1000);
    return () => { off = true; clearInterval(t); };
  }, [view.child, view.state, settled]);

  const mine = detail?.child === view.child ? detail : null;
  const cores = mine?.versions.filter((v) => v.subject === mine.core) ?? [];
  const own = mine?.versions.filter((v) => v.subject === mine.id) ?? [];
  const mistake = [...cores, ...own].find((v) => v.report && v.report.verdict !== "passed");
  const last = [...own].reverse().find((v) => v.report) ?? null;
  const draft = last?.madeBy === "reserve" ? ([...own].reverse().find((v) => v.report && v.madeBy !== "reserve") ?? null) : null;
  const kind = mine?.versions.flatMap((v) => v.report?.lines ?? []).find((l) => l.verdict === "wrong" || l.verdict === "not_checked")?.kind;

  return (
    <section aria-label={`Lesson of ${childName(view.child)}`} className="min-w-0">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-2xl font-semibold">{childName(view.child)}</h2>
          <p className="text-soft">Grade {view.grade} · {view.skill} · {view.theme} · starts {view.start}</p>
        </div>
        <Button onClick={onClose} aria-label="Close the lesson">Close</Button>
      </div>
      <Fail text={error} />
      {!mine && !error && <p className="mt-4 text-soft">Loading the lesson.</p>}
      {mine && own.length === 0 && cores.length === 0 && <p className="mt-4 text-soft">Nothing is written yet. Press “Prepare tomorrow’s lessons”.</p>}
      {mine && (own.length > 0 || cores.length > 0) && (
        <>
          <div className="mt-4 flex flex-wrap items-center gap-2"><StateChip state={view.state} /><span className="rounded border border-line px-2 py-0.5 text-[13px] text-soft">{last?.madeBy === "reserve" ? "stored reserve lesson in place" : "stored draft"}</span>{view.note && <span className="text-[14px] text-soft">{view.note}.</span>}</div>
          {draft?.report && <div className="mt-3"><span className="text-soft">The draft: </span><Counts report={draft.report} /></div>}
          {last?.report && <div className={draft ? "mt-1" : "mt-3"}>{draft && <span className="text-soft">The reserve lesson: </span>}<Counts report={last.report} /></div>}
          {kind && WHY[kind] && <p className="mt-3 border-l-4 border-pen/50 pl-3">{WHY[kind]}</p>}

          <h3 className="mt-6 font-semibold">What happened to this lesson</h3>
          <ol className="mt-3 grid gap-3 sm:grid-cols-2">
            {cores.map((v, i) => <VersionCard key={v.hash + i} v={v} before={cores[i - 1]} core first={v === mistake} />)}
            {own.map((v, i) => <VersionCard key={v.hash + i} v={v} before={v.madeBy === "repair" ? own[i - 1] : undefined} core={false} first={v === mistake} />)}
          </ol>
          {cores.length > 0 && <p className="mt-3 text-[14px] text-soft">
            {mine.sharedWith.length ? `The core is the maths without a theme. It was written once and also serves ${mine.sharedWith.map(childName).join(", ")}.` : "The core is the maths without a theme. In this sample only one child needs this one."}
          </p>}

          {last?.report && (
            <>
              <h3 className="mb-3 mt-6 font-semibold">{view.state === "ready" || view.readyAt ? "The lesson the child gets, line by line" : "The newest text, line by line"}</h3>
              <LineTable lines={last.report.lines} marked={last.madeBy === "repair" ? last.changed : []} />
            </>
          )}
        </>
      )}
    </section>
  );
}
