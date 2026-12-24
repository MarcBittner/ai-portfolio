import { useEffect, useState } from "react";
import * as api from "./api";
import type { Desk } from "./App";
import { Source } from "./Source";
import type { Claim, Gap, Guide, Result, Sentence, Work } from "./types";
import { pieces, rewrite } from "./view";

type Props = Desk & { guide: Guide; after: (fresh: Result | null) => void };

const HEAD = {
  false: "This is no longer true",
  hold: "Do not print a value yet",
  check: "Check this by hand",
  signed: "Checked by you",
  ok: "This is still true",
  none: "",
};

export function SentencePanel(props: Props & { s: Sentence }) {
  const { work, result, busy, apply, guide, s, after } = props;
  const [wording, setWording] = useState(s.suggestion ?? s.text);
  const [editing, setEditing] = useState(s.verdict === "false");
  const open = s.claims.filter((c) => c.verdict !== "ok");
  const shown = open.length ? open : s.claims;
  const conflict = result.conflicts.find((c) => s.claims.some((k) => k.fact_id === c.fact_id));
  const never = open.some((c) => c.verdict === "false" && !c.since);

  return (
    <div className={`card ${s.verdict}`}>
      <h2>{never && s.verdict === "false" ? "This was already wrong" : HEAD[s.verdict]}</h2>
      <blockquote>
        {pieces(s.text).map((p, i) => (p.bold ? <strong key={i}>{p.text}</strong> : p.text))}
      </blockquote>
      {s.note && <p className="noted">Your check: {s.note}</p>}

      {s.verdict === "hold" && conflict ? (
        <Hold {...props} fact={conflict.fact_id} />
      ) : (
        shown.map((c, i) => <Proof key={i} c={c} />)
      )}

      {s.verdict !== "hold" &&
        (editing ? (
          <Wording
            {...props}
            s={s}
            wording={wording}
            setWording={setWording}
            use={async () => after(await apply(rewrite(work, guide.id, s, wording), "New wording saved and tested."))}
          />
        ) : (
          <button disabled={busy} onClick={() => setEditing(true)}>
            Edit this sentence
          </button>
        ))}

      {(s.verdict === "false" || s.verdict === "check") && (
        <HandCheck {...props} mark={s.key} label={s.verdict === "false" ? "The tool is wrong about this one" : "What did you see in the live app?"} />
      )}
    </div>
  );
}

function Proof({ c }: { c: Claim }) {
  return (
    <div className="claim">
      <p>{c.reason}</p>
      {c.before && c.since && <Source at={c.before} what={`Release ${c.before.version}`} />}
      {(c.after || c.since) && <Source at={c.after} what={c.after ? `Release ${c.after.version}, live` : "Live release"} />}
    </div>
  );
}

function Hold({ work, result, busy, apply, attempt, say, fact }: Props & { fact: string }) {
  const c = result.conflicts.find((x) => x.fact_id === fact)!;
  return (
    <>
      <p>
        The screen tells people one thing and the flow does another. Whichever value you print,
        half the evidence is against you. Ask the developer.
      </p>
      <Source at={c.screen} what="The screen says" />
      <Source at={c.flow} what="The flow does" />
      <p className="question">{c.question}</p>
      <div className="row">
        <button
          onClick={() =>
            void attempt(async () => {
              await navigator.clipboard.writeText(c.question).catch(() => {
                throw new Error("The browser did not allow copying. Select the question and copy it.");
              });
              say("Question copied.");
            })
          }
        >
          Copy question
        </button>
        <button
          className="primary"
          disabled={busy}
          onClick={() =>
            void apply(
              { ...work, rulings: [...work.rulings, c.fact_id] },
              "Recorded: the flow is right. The guides are tested against the flow.",
            )
          }
        >
          Developer says the flow is right
        </button>
      </div>
    </>
  );
}

function Wording(
  props: Props & { s: Sentence; wording: string; setWording: (t: string) => void; use: () => void },
) {
  const { work, guide, s, wording, setWording, use, busy } = props;
  const [verdict, setVerdict] = useState<{ good: boolean; text: string } | null>(null);
  const same = wording.trim() === s.text;

  useEffect(() => {
    setVerdict(null);
    if (!wording.trim() || same) return;
    let stale = false;
    const timer = setTimeout(async () => {
      const next = rewrite(work, guide.id, s, wording);
      const only: Work = { ...next, documents: next.documents.filter((d) => d.id === guide.id) };
      const end = s.start + Array.from(wording.trim()).length;
      try {
        const fresh = await api.check(only);
        if (stale) return;
        const mine = fresh.documents[0].blocks
          .flatMap((b) => b.sentences)
          .filter((x) => x.start >= s.start && x.start < end);
        const wrong = mine.flatMap((x) => x.claims).find((c) => c.verdict !== "ok");
        const tested = mine.some((x) => x.verdict !== "none");
        setVerdict(
          wrong
            ? { good: false, text: wrong.reason }
            : tested
              ? { good: true, text: `Matches release ${fresh.live}.` }
              : { good: true, text: "Nothing in this wording can be tested. It no longer counts." },
        );
      } catch (e) {
        if (!stale) setVerdict({ good: false, text: (e as Error).message });
      }
    }, 350);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [wording, same, work, guide.id, s]);

  return (
    <div className="wording">
      <label htmlFor="wording">{s.suggestion ? "Suggested wording" : "Your wording"}</label>
      <textarea id="wording" rows={4} value={wording} onChange={(e) => setWording(e.target.value)} />
      {wording.includes("**") && (
        <p className="small">Text between ** and ** is bold in the guide.</p>
      )}
      <p role="status" className={verdict ? (verdict.good ? "good" : "bad") : ""}>
        {verdict ? verdict.text : same ? "Change the sentence. It is tested as you type." : "Testing…"}
      </p>
      <button className="primary" disabled={busy || same || !wording.trim()} onClick={use}>
        Use this wording
      </button>
    </div>
  );
}

function HandCheck({ work, result, busy, apply, after, mark, label }: Props & { mark: string; label: string }) {
  const [note, setNote] = useState("");
  return (
    <details className="hand" open={label.startsWith("What")}>
      <summary>{label}</summary>
      <label htmlFor="note">What you saw in the live app</label>
      <textarea id="note" rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
      <p className="small">
        Counts for release {result.live} only. The next release asks again.
      </p>
      <button
        disabled={busy || note.trim().length < 8}
        onClick={async () =>
          after(await apply({ ...work, signoffs: { ...work.signoffs, [mark]: note.trim() } }, "Your check is recorded."))
        }
      >
        Record my check
      </button>
    </details>
  );
}

export function GapPanel(props: Props & { gap: Gap }) {
  const { work, busy, apply, guide, gap, after } = props;
  const add = async () => {
    const documents = work.documents.map((d) =>
      d.id === guide.id ? { ...d, text: gap.result_text as string } : d,
    );
    after(await apply({ ...work, documents }, "Step added. The steps after it are renumbered."));
  };
  return (
    <div className="card check">
      <h2>{gap.title}</h2>
      <p>{gap.why}</p>
      {gap.note && <p className="noted">Your check: {gap.note}</p>}
      <Source at={gap.before} what={`Release ${gap.before?.version ?? props.result.first}`} />
      <Source at={gap.after} what={`Release ${props.result.live}, live`} />
      {gap.result_text && (
        <div className="wording">
          <p>
            Suggested step: <strong>{pieces(gap.suggestion ?? "").map((p) => p.text).join("")}</strong>
          </p>
          <button className="primary" disabled={busy} onClick={() => void add()}>
            Add this step
          </button>
        </div>
      )}
      {!gap.note && (
        <HandCheck {...props} mark={gap.key} label={gap.result_text ? "It does not belong in this guide" : "What did you see in the live app?"} />
      )}
    </div>
  );
}
