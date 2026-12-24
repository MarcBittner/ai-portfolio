import { useCallback, useEffect, useState } from "react";
import * as api from "./api";
import { CheckScreen } from "./CheckScreen";
import { DataScreen } from "./DataScreen";
import { DeskScreen } from "./DeskScreen";
import type { Question, State } from "./types";
import { VersionsScreen } from "./VersionsScreen";
import { hashOf, screenAt, screens, type Screen } from "./view";

export type Shared = {
  state: State;
  /** Takes the new state and says in one line what happened. */
  update: (state: State, said: string) => void;
  /** Shows why something failed. After a conflict it also loads what the other person published. */
  fail: (error: unknown) => void;
  /** Takes the last error away, because the visitor tries again. */
  calm: () => void;
};

export function App() {
  const [state, setState] = useState<State>();
  const [screen, setScreen] = useState<Screen>(() => screenAt(location.hash));
  const [said, setSaid] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [resetting, setResetting] = useState(false);
  const [question, setQuestion] = useState<Question>();

  const update = useCallback((next: State, text: string) => { setState(next); setSaid(text); setErrors([]); }, []);
  const fail = useCallback((error: unknown) => {
    setSaid("");
    setErrors(error instanceof api.ApiError ? error.errors : ["Something went wrong in this page. Load it again."]);
    if (error instanceof api.ApiError && error.status === 409) api.open().then(setState, () => undefined);
  }, []);
  const calm = useCallback(() => setErrors([]), []);
  const load = useCallback(() => { setErrors([]); api.open().then(setState, fail); }, [fail]);
  useEffect(load, [load]);

  // The address names the screen, so that the browser's back button and a reload stay inside the desk.
  useEffect(() => {
    const moved = () => { setScreen(screenAt(location.hash)); setSaid(""); if (state) setErrors([]); window.scrollTo(0, 0); };
    window.addEventListener("popstate", moved);
    return () => window.removeEventListener("popstate", moved);
  }, [state]);
  const show = (next: Screen) => { if (next !== screen) history.pushState(null, "", hashOf(next)); setScreen(next); window.scrollTo(0, 0); };
  const go = (next: Screen) => { show(next); if (state) { setSaid(""); setErrors([]); } };
  const restart = (s: State, text: string) => { show("Turned away"); setQuestion(undefined); update(s, text); };
  const reset = () => { setResetting(true); api.reset().then((s) => restart(s, "The sample data is back."), fail).finally(() => setResetting(false)); };
  const shared = state && { state, update, fail, calm };

  return (
    <>
      <header className="top">
        <div className="wrap bar">
          <strong className="brand">Journal access change desk</strong>
          <nav aria-label="Screens">
            {screens.map((s) => <button key={s} className="tab" aria-current={s === screen ? "page" : undefined} onClick={() => go(s)}>{s}</button>)}
          </nav>
          <button className="quiet" disabled={resetting} onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main className="wrap">
        <div aria-live="polite" className={errors.length > 0 ? "stick" : undefined}>
          {said && <p className="note good">{said}</p>}
          {errors.length > 0 && <div className="note bad" role="alert">{errors.map((e) => <p key={e}>{e}</p>)}{!state && <button onClick={load}>Try again</button>}</div>}
        </div>
        {!shared && errors.length === 0 && <p>Replaying the week.</p>}
        {shared && screen === "Turned away" && <DeskScreen {...shared} check={(q) => { setQuestion(q); go("Check one reader"); }} />}
        {shared && screen === "Check one reader" && <CheckScreen {...shared} start={question} keep={setQuestion} />}
        {shared && screen === "Versions" && <VersionsScreen {...shared} />}
        {shared && screen === "Your data" && <DataScreen {...shared} done={(s) => restart(s, "Your tables are loaded as version 1.")} />}
      </main>
    </>
  );
}
