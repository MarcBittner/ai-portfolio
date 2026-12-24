"use client";
import { type ReactNode, useEffect, useRef } from "react";
import type { Para, Seg } from "@/lib/engine/types";
import type { ClauseView } from "@/lib/view";

const Marked = ({ segs }: { segs: Seg[] }) =>
  segs.map((s, i) => (s.t === "ins" ? <ins key={i}>{s.s}</ins> : s.t === "del" ? <del key={i}>{s.s}</del> : <span key={i}>{s.s}</span>));

/** The contract with one set of changes marked in place. */
export function overlay(clauses: ClauseView[], changes: Para[]): Para[] {
  const by = new Map(changes.map((p) => [p.id, p]));
  const out: Para[] = clauses.map((c, i) => by.get(c.id) ?? {
    id: c.id, prevId: clauses[i - 1]?.id ?? null, depth: c.depth, number: c.number, oldNumber: c.number,
    heading: c.heading, state: "same", segs: [{ t: "same", s: c.text }],
  });
  for (const p of changes.filter((x) => x.state === "added")) out.splice(out.findIndex((x) => x.id === p.prevId) + 1, 0, p);
  return out;
}

interface Props {
  paras: Para[];
  /** Scrolls to the first change when this changes. */
  focus: string;
  title: string;
  onEdit?: (id: string) => void;
  editing?: string | null;
  editor?: ReactNode;
}

export function Paper({ paras, focus, title, onEdit, editing, editor }: Props) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current;
    const hit = el?.querySelector<HTMLElement>("[data-first]");
    if (el && hit) el.scrollTo({ top: hit.offsetTop - el.clientHeight / 3 });
  }, [focus]);
  const first = paras.findIndex((p) => p.state !== "same");
  return (
    <div className="paper" ref={box} tabIndex={0} role="region" aria-label={title}>
      <h2>{title}</h2>
      {paras.map((p, i) => {
        const Tag = p.depth === 1 ? "h3" : "div";
        return (
          <Tag key={`${p.id}-${p.state}`} data-first={i === first ? "" : undefined} className={`cl d${Math.min(p.depth, 4)} ${p.state}`}>
            {p.depth > 0 && (
              <span className="no">
                {p.state === "deleted" ? <del>{p.oldNumber}</del> : p.state === "added" ? <ins>{p.number}</ins>
                  : p.number !== p.oldNumber ? <><del>{p.oldNumber}</del> <ins>{p.number}</ins></> : p.number}
              </span>
            )}
            {editing === p.id ? editor : (
              <span className="tx">
                {p.heading && (p.state === "added" ? <ins>{p.heading}</ins> : p.state === "deleted" ? <del>{p.heading}</del> : p.heading)}
                {p.heading && p.segs.length > 0 && " "}
                <Marked segs={p.segs} />
                {onEdit && p.state !== "deleted" && p.state !== "added" && p.segs.some((s) => s.s) && (
                  <button type="button" className="quiet edit" onClick={() => onEdit(p.id)} aria-label={`Edit clause ${p.oldNumber || "text"}`}>Edit</button>
                )}
              </span>
            )}
          </Tag>
        );
      })}
    </div>
  );
}
