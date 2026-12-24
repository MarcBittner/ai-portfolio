"use client";
import type { Line, Report } from "@/proof/types.ts";
import { VerdictChip, plural } from "./ui.tsx";

/** The share that nobody could check comes first: it is the part a person still has to read. */
export function Counts({ report }: { report: Report }) {
  const c = report.counts;
  return (
    <p className="inline">
      <strong className={c.not_checked ? "text-ask" : ""}>{c.not_checked} of {plural(c.total, "line")} not checked</strong>
      {" · "}<span className={c.wrong ? "font-semibold text-pen" : ""}>{c.wrong} wrong</span>
      {" · "}{c.right} right{c.words ? ` · ${c.words} without a number` : ""}
    </p>
  );
}

export function LineTable({ lines, marked = [] }: { lines: Line[]; marked?: string[] }) {
  return (
    <div className="overflow-x-auto rounded-md border border-line bg-sheet">
      <table className="w-full border-collapse text-left text-[15px]">
        <thead className="text-[13px] text-soft"><tr><th className="px-3 py-2 font-medium">Place</th><th className="px-3 py-2 font-medium">Line</th><th className="px-3 py-2 font-medium">Verdict</th></tr></thead>
        <tbody>
          {lines.map((l) => (
            <tr key={l.id} className={`border-t border-line align-top ${marked.includes(l.id) ? "bg-tick-bg/60" : ""}`}>
              <td className="whitespace-nowrap px-3 py-2 text-[13px] text-soft">{l.label}</td>
              <td className="min-w-48 px-3 py-2">
                <span className={`break-words ${l.verdict === "wrong" ? "pen" : ""}`}>{l.text}</span>
                {l.reason && <span className={`mt-1.5 block text-[14px] ${l.verdict === "wrong" ? "text-pen" : "text-ask"}`}>{l.reason}</span>}
              </td>
              <td className="px-3 py-2"><VerdictChip verdict={l.verdict} choice={l.label.startsWith("choice")} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
