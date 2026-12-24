import { useMemo, useRef, useState } from "react";
import { checkLetter, fill, LANGUAGES, maskLetter, type Row } from "./letter";
import { phraseDraft } from "./phrases";
import { LETTERS } from "./sample";
import { decisionsOf, type State } from "./store";
import { Chip } from "./parts";

const NAMES: Record<Row["kind"], string> = {
  date: "Date", time: "Time", money: "Amount", phone: "Phone", percent: "Percent", web: "Web or mail address", case: "Case number", number: "Number",
  words: "Written in words", term: "Required term", language: "Language", lines: "Lines",
};
const MARKS = { ok: ["✓", "Same"], look: ["!", "Look"], bad: ["✕", "Wrong"] } as const;
const MAX = 8000;

export interface Draft { stream: string; english: string; translation: string; origin: { source: "model" | "rules" | "sample"; text: string } | null }
export const firstDraft = (s: State): Draft => {
  const spanish = s.streams.find((x) => x.language === "Spanish" && x.letter === LETTERS[0].name);
  return { stream: (spanish ?? s.streams[0]).id, english: LETTERS[0].english, translation: "", origin: null };
};

export function LetterPage({ state, draft, set }: { state: State; draft: Draft; set: (d: (old: Draft) => Draft) => void }) {
  const [busy, setBusy] = useState(false);
  const request = useRef(0);
  const d = decisionsOf(state).find((x) => x.stream.id === draft.stream) ?? decisionsOf(state)[0];
  const language = d.stream.language;
  const { english, translation, origin } = draft;
  const result = useMemo(() => (english.trim() && translation.trim() ? checkLetter(english, translation, language) : null), [english, translation, language]);
  // A change while the model still writes makes its answer worthless.
  const edit = (part: Partial<Draft>) => { request.current++; setBusy(false); set((old) => ({ ...old, ...part })); };

  async function translate() {
    const mine = ++request.current;
    setBusy(true);
    const { text, facts } = maskLetter(english);
    let answer: { source: string; text: string | null; why: string } = { source: "rules", text: null, why: "The server did not answer." };
    if (!LANGUAGES.includes(language)) answer.why = `The model is only asked for ${LANGUAGES.join(", ")}.`;
    else {
      try {
        const r = await fetch("/api/draft", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ language, text }), signal: AbortSignal.timeout(30_000) });
        if (r.ok) answer = await r.json();
        else if (r.status === 422 || r.status === 413) answer.why = "This letter could not be sent to the model.";
      } catch { /* the plain draft below is the answer */ }
    }
    if (mine !== request.current) return;
    setBusy(false);
    if (answer.source === "model" && answer.text) {
      set((old) => ({ ...old, translation: fill(answer.text!, facts, language), origin: { source: "model", text: "A model translated the words. It saw marks instead of dates, amounts and numbers written in digits, and code put those back in." } }));
      return;
    }
    const plain = phraseDraft(english, language);
    const left = plain.untranslated ? ` ${plain.untranslated === 1 ? "One sentence has" : `${plain.untranslated} sentences have`} no stored translation and stayed in English.` : "";
    set((old) => ({ ...old, translation: plain.text, origin: { source: "rules", text: `${answer.why} This draft is put together from sample sentences stored in the page. No certified translator has reviewed them.${left}` } }));
  }

  const sample = LETTERS.find((l) => l.english === english);
  const bad = result?.rows.filter((r) => r.status === "bad").length ?? 0;
  const look = result?.rows.filter((r) => r.status === "look").length ?? 0;
  const next = { stopped: "AI drafts of this letter are stopped. A translator has to write it.", hand: "AI drafts of this letter are off. A translator has to write it.",
    read: "A qualified person still reads it before it is sent.", spot: "Letters of this kind go out without a reader. A person reads a sample each week." }[d.verdict];
  return (
    <>
      <h1>Check one letter before it goes out</h1>
      <p className="lead">Code compares the facts of the English letter with the translation, line by line. It reads facts, not meaning. Please do not paste a real person’s letter.</p>
      <div className="bar">
        <div className="field"><label htmlFor="kind">Kind of letter</label>
          <select id="kind" value={d.stream.id} onChange={(e) => edit({ stream: e.target.value, translation: "", origin: null })}>
            {state.streams.map((s) => <option key={s.id} value={s.id}>{s.letter}, {s.language} ({s.partner})</option>)}
          </select></div>
        <div className="field"><label htmlFor="sample">Sample letter</label>
          <select id="sample" value={sample?.name ?? ""} onChange={(e) => { const l = LETTERS.find((x) => x.name === e.target.value); if (l) edit({ english: l.english, translation: "", origin: null }); }}>
            {!sample && <option value="">Your own text</option>}
            {LETTERS.map((l) => <option key={l.name}>{l.name}</option>)}
          </select></div>
      </div>
      <div className="two even">
        <div className="field"><label htmlFor="english"><b>English letter</b></label>
          <textarea id="english" rows={8} maxLength={MAX} value={english} onChange={(e) => edit({ english: e.target.value })} /></div>
        <div className="field"><label htmlFor="translation"><b>Translation into {language}</b></label>
          <textarea id="translation" rows={8} maxLength={MAX * 2} value={translation} placeholder="Paste a translation, or press a button below." onChange={(e) => edit({ translation: e.target.value, origin: null })} /></div>
      </div>
      <div className="actions">
        <button onClick={translate} disabled={busy || !english.trim()}>{busy ? "Translating…" : "Draft a translation"}</button>
        <button className="second" onClick={() => {
          const l = sample ?? LETTERS[0];
          const spanish = language === "Spanish" ? d.stream : state.streams.find((s) => s.language === "Spanish" && s.letter === l.name) ?? state.streams.find((s) => s.language === "Spanish");
          edit({ english: l.english, translation: l.faulty, stream: spanish?.id ?? d.stream.id, origin: { source: "sample", text: "A Spanish draft that reads well and has mistakes in it." } });
        }}>Show a draft with mistakes</button>
      </div>
      {origin && <p className={`source ${origin.source}`} role="status">{origin.text}</p>}
      {result && (
        <section className={`result ${result.verdict}`}>
          <h2>{result.verdict === "block" ? `Do not send: ${bad} ${bad === 1 ? "thing is" : "things are"} wrong` : result.verdict === "look" ? `Look at ${look} ${look === 1 ? "thing" : "things"} before it goes on` : result.rows.length ? "The facts match. The meaning is not checked." : "Nothing to compare"}</h2>
          <p>{result.verdict === "block" ? "Someone has to correct the translation first. Edit it above and the check runs again." : <><Chip verdict={d.verdict} /> {result.verdict === "look" ? "Compare what is marked “Look” first. " : ""}{next}</>}</p>
          {result.rows.length ? <div className="scroll">
            <table className="stack">
              <thead><tr><th>Result</th><th>Fact</th><th>English letter</th><th>Translation</th><th>Note</th></tr></thead>
              <tbody>{result.rows.map((r, i) => (
                <tr key={i}>
                  <td><span className={`chip ${r.status}`}><b aria-hidden="true">{MARKS[r.status][0]}</b> {MARKS[r.status][1]}</span></td>
                  <td>{NAMES[r.kind]}</td><td data-label="English letter" className="wide">{r.english || "–"}</td><td data-label="Translation" className="wide">{r.found || "–"}</td><td className="why">{r.note}</td>
                </tr>))}
              </tbody>
            </table>
          </div> : <p>The check found no dates, amounts or other facts in the English letter. It says nothing about this translation.</p>}
        </section>
      )}
    </>
  );
}
