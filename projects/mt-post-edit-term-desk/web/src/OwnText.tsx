import { useState } from "react";
import { LOCALES, type Desk } from "./desk";
import { GLOSSARY } from "./data/sample";
import { newLines } from "./engine/check";
import { MAX_CHARS, readFile } from "./engine/files";
import { parseGlossary } from "./engine/glossary";
import { LANGUAGE } from "./engine/text";
import type { Locale } from "./engine/types";

const EXAMPLE = "The security team ran a safety test.\tDas Sicherheitsteam führte einen Sicherheitstest durch.";

export function OwnText({ desk, model, use, close }: { desk: Desk; model: boolean; use: (d: Desk) => void; close: () => void }) {
  const [locale, setLocale] = useState<Locale>(desk.locale);
  const [text, setText] = useState("");
  const [name, setName] = useState("pasted");
  const [glossary, setGlossary] = useState(desk.glossary);
  const [errors, setErrors] = useState<string[]>([]);

  const pickLocale = (l: Locale) => {
    if (glossary === GLOSSARY[locale]) setGlossary(GLOSSARY[l]);
    setLocale(l);
  };
  const file = async (f: File | undefined, put: (t: string, n: string) => void) => {
    if (!f) return;
    if (f.size > MAX_CHARS * 3) return setErrors([`${f.name} is too large. The limit is 1 MB of text.`]);
    put(await f.text(), f.name);
    setErrors([]);
  };
  const start = () => {
    const r = readFile(name, text);
    const g = parseGlossary(glossary);
    if (r.error) return setErrors([r.error]);
    if (g.problems.length) return setErrors([...g.problems.slice(0, 5), "Correct the glossary, or remove these rows."]);
    if (g.entries.length > 1000) return setErrors([`The glossary has ${g.entries.length} rows. The limit is 1,000.`]);
    if (r.locale && r.locale !== locale) {
      pickLocale(r.locale);
      return setErrors([`The file says its target is ${LANGUAGE[r.locale]}. The language is now set to that. Look at the glossary and press the button again.`]);
    }
    use({ locale, glossary, lines: newLines(r.pairs), decisions: {}, asked: [], own: true, xliff: r.xliff });
  };

  return (
    <section className="own" aria-labelledby="ownhead">
      <h2 id="ownhead">Use your own text</h2>
      <p>Up to 500 lines. The text stays in this browser{model ? ", except a line for which you press Suggest an edit: that line goes to the language model" : ""}.</p>
      <label>Target language <select value={locale} onChange={(e) => pickLocale(e.target.value as Locale)}>{LOCALES.map((l) => <option key={l} value={l}>{LANGUAGE[l]}, {l}</option>)}</select></label>
      <div className="two">
        <div>
          <label htmlFor="owntext">Source and machine target, one pair per line with a tab between them, or an XLIFF 1.2 file</label>
          <textarea id="owntext" rows={9} value={text} placeholder={EXAMPLE} onChange={(e) => { setText(e.target.value); setName("pasted"); }} />
          <div className="row">
            <input type="file" aria-label="Choose a text file" accept=".xlf,.xliff,.tsv,.txt,.csv" onChange={(e) => file(e.target.files?.[0], (t, n) => { setText(t); setName(n); })} />
            <button className="quiet" onClick={() => { setLocale("de-DE"); setGlossary(GLOSSARY["de-DE"]); setText(EXAMPLE); setName("pasted"); }}>Fill in an example</button>
          </div>
        </div>
        <div>
          <label htmlFor="ownglossary">Glossary: term, meaning, clue words, approved, do not use, other options. Two columns are enough: term, approved</label>
          <textarea id="ownglossary" rows={9} value={glossary} onChange={(e) => setGlossary(e.target.value)} />
          <div className="row"><input type="file" aria-label="Choose a glossary file" accept=".tsv,.txt,.csv" onChange={(e) => file(e.target.files?.[0], (t) => setGlossary(t))} /></div>
        </div>
      </div>
      {errors.length > 0 && <ul className="errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
      <div className="row"><button onClick={start}>Check this text</button><button className="quiet" onClick={close}>Cancel</button></div>
    </section>
  );
}
