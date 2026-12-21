"use client";
import { useState, type ReactElement } from "react";
import type { Kind } from "@/lib/engine/types";
import { Audit } from "./resolver/Audit";
import { Entities } from "./resolver/Entities";
import { Eval } from "./resolver/Eval";
import { Queue } from "./resolver/Queue";
import { Sources } from "./resolver/Sources";
import { Start } from "./resolver/Start";
import { Transfers } from "./resolver/Transfers";

const TABS: Record<Kind, [string, string][]> = {
  sports: [["transfers", "1 · Transfers"], ["queue", "2 · Review queue"], ["entity", "3 · Athletes"], ["eval", "4 · Accuracy"], ["audit", "Audit log"], ["src", "Source records"]],
  customer: [["start", "1 · Link"], ["entity", "2 · Entities"], ["queue", "3 · Review queue"], ["eval", "4 · Eval"], ["audit", "Audit log"], ["src", "Sources vs linker view"]],
};

const INTRO: Record<Kind, [string, string]> = {
  sports: ["Transfer portal athlete resolver", "Portal entries, new-school rosters and JUCO records list the same athletes with nicknames, typos, abbreviated schools, position changes and missing fields, and with no shared ID. Rules link the clear cases, an AI suggests on the unclear ones, a person approves, and every link is scored against a hidden answer key. Athletes and schools are made up."],
  customer: ["Fragmented-data entity resolver", "Three systems hold the same people under different spellings. Sources tokenise their own data, so the linker only sees hashes and Bloom filters. Rules decide the clear cases, an AI triages the grey zone, a person approves or rejects, and every decision is audited and scored against a hidden answer key. Synthetic data only."],
};

const VIEWS: Record<string, (p: { kind: Kind }) => ReactElement> = {
  transfers: Transfers, start: Start, entity: Entities, queue: Queue, eval: Eval, audit: Audit, src: Sources,
};

export function Resolver({ kind }: { kind: Kind }) {
  const [tab, setTab] = useState(TABS[kind][0][0]);
  const [title, intro] = INTRO[kind];
  const View = VIEWS[tab];
  return (
    <>
      <h1>{title}</h1>
      <p className="lead">{intro}</p>
      <div className="tabs" role="tablist">
        {TABS[kind].map(([k, label]) => (
          <button key={k} type="button" role="tab" aria-selected={k === tab} className={k === tab ? "on" : ""} onClick={() => setTab(k)}>{label}</button>
        ))}
      </div>
      <View kind={kind} />
    </>
  );
}
