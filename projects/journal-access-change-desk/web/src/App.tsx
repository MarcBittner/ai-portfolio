import { useCallback, useEffect, useState } from "react";
import * as api from "./api";
import { CheckScreen } from "./CheckScreen";
import { DataScreen } from "./DataScreen";
import { DeskScreen } from "./DeskScreen";
import type { Question, State } from "./types";
import { VersionsScreen } from "./VersionsScreen";

const screens = ["Turned away", "Check one reader", "Versions", "Your data"] as const;
type Screen = (typeof screens)[number];

export type Shared = {
  state: State;
  /** Takes the new state and says in one line what happened. */
  update: (state: State, said: string) => void;
  /** Shows why something failed. After a conflict it also loads what the other person published. */
  fail: (error: unknown) => void;
};

export function App() {
  const [state, setState] = useState<State>();
  const [screen, setScreen] = useState<Screen>("Turned away");
  const [said, setSaid] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [question, setQuestion] = useState<Question>();

  const update = useCallback((next: State, text: string) => { setState(next); setSaid(text); setErrors([]); }, []);
  const fail = useCallback((error: unknown) => {
    setSaid("");
    setErrors(error instanceof api.ApiError ? error.errors : ["Something went wrong in this page. Load it again."]);
    if (error instanceof api.ApiError && error.status === 409) api.open().then(setState, () => undefined);
  }, []);
  const load = useCallback(() => { setErrors([]); api.open().then(setState, fail); }, [fail]);
  useEffect(load, [load]);

  const go = (next: Screen) => { setScreen(next); setSaid(""); setErrors([]); };
  const reset = () => api.reset().then((s) => { setScreen("Turned away"); setQuestion(undefined); update(s, "The sample data is back."); }, fail);
  const shared = state && { state, update, fail };

  return (
    <>
      <header className="top">
        <div className="wrap bar">
          <strong className="brand">Journal access change desk</strong>
          <nav aria-label="Screens">
            {screens.map((s) => <button key={s} className="tab" aria-current={s === screen ? "page" : undefined} onClick={() => go(s)}>{s}</button>)}
          </nav>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main className="wrap">
        <div aria-live="polite">
          {said && <p className="note good">{said}</p>}
          {errors.length > 0 && <div className="note bad" role="alert">{errors.map((e) => <p key={e}>{e}</p>)}{!state && <button onClick={load}>Try again</button>}</div>}
        </div>
        {!shared && errors.length === 0 && <p>Replaying the week.</p>}
        {shared && screen === "Turned away" && <DeskScreen {...shared} check={(q) => { setQuestion(q); go("Check one reader"); }} />}
        {shared && screen === "Check one reader" && <CheckScreen {...shared} start={question} keep={setQuestion} />}
        {shared && screen === "Versions" && <VersionsScreen {...shared} />}
        {shared && screen === "Your data" && <DataScreen {...shared} done={(s) => { setScreen("Turned away"); setQuestion(undefined); update(s, "Your tables are loaded as version 1."); }} />}
      </main>
    </>
  );
}
