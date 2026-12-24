import { useEffect, useMemo, useState } from "react";
import { Decide, type Said } from "./Decide";
import { Detail } from "./Detail";
import { Grid } from "./Grid";
import { Inputs, OwnQuarter } from "./Inputs";
import { Note } from "./Note";
import { advise, holdsUntil, type Advice } from "./model/advise";
import { newsFor, type News } from "./model/news";
import { run, sameMove } from "./model/plan";
import { load, save, start, type Saved } from "./model/saved";
import { effect, headline, moveText, num } from "./model/words";
import type { Move, Quarter } from "./model/types";

export function App() {
  const [s, setS] = useState<Saved>(() => load(localStorageOrNull()));
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState<Said>(null);
  const [own, setOwn] = useState(false);
  const [picked, setPicked] = useState("Postpartum recovery view");
  const { quarter: q, moves, heard } = s;
  const chosen = q.launches.some((l) => l.id === picked) ? picked : q.launches[0].id;

  useEffect(() => save(localStorageOrNull(), s), [s]);

  const before = useMemo(() => run(q, []), [q]);
  const now = useMemo(() => run(q, moves), [q, moves]);
  const holds = useMemo(() => holdsUntil(q, moves), [q, moves]);
  const head = headline(q, now);
  const repairing = s.adopted && moves.length > 0;

  const change = (next: Partial<Saved>, say: Said = null) => {
    setS({ ...s, ...next });
    setAdvice(null);
    setSaid(say);
  };
  const edit = (quarter: Quarter) => change({ quarter });
  const act = (m: Move) => {
    const e = effect(q, moves, m);
    if (e.ok) change({ moves: [...moves, m] }, { ...e, title: moveText(q, m) });
    else setSaid({ ...e, title: `Refused: ${moveText(q, m)}` });
  };
  const find = () => {
    setBusy(true);
    setSaid(null);
    // Lets the button repaint before the search takes the thread.
    setTimeout(() => {
      setAdvice(advise(q, repairing ? moves : []));
      setBusy(false);
    }, 30);
  };
  const hear = (n: News) => {
    const quarter = n.apply(q);
    const then = run(quarter, moves);
    change({ quarter, heard: [...heard, n.id] }, {
      ok: then.helped >= now.helped, title: n.said.replace(/\.$/, ""),
      text: `${then.shipped === now.shipped ? `Still ${now.shipped}` : `${now.shipped} launches become ${then.shipped}`}${then.shipped === now.shipped ? " launches ship" : ""}. Members helped a month: ${num(now.helped)} to ${num(then.helped)}.`,
    });
  };
  const reset = () => { setS(start()); setAdvice(null); setSaid(null); setOwn(false); setPicked("Postpartum recovery view"); };

  return (
    <main>
      <header>
        <p className="brand">Women's health launches, this quarter</p>
        <div className="row"><button onClick={() => setOwn(!own)} aria-expanded={own}>Use my own quarter</button><button onClick={reset}>Reset sample data</button></div>
      </header>
      {own && <OwnQuarter q={q} close={() => setOwn(false)} load={(quarter) => { change({ quarter, moves: [], heard: [], adopted: false }); setOwn(false); }} />}
      <div className="top">
        <div><h1>{head.main}</h1><p>{head.sub}</p></div>
        <div className="figure"><strong>{num(now.helped)}</strong><span>members helped a month by launches in the quarter{moves.length > 0 && `, ${num(before.helped)} with no change`}</span></div>
      </div>
      <Grid q={q} before={before} now={now} chosen={chosen} choose={setPicked} />
      <div className="two">
        <div>
          <Decide q={q} moves={moves} now={now} said={said} advice={advice} busy={busy} holds={holds} news={newsFor(q)} heard={heard} repairing={repairing}
            act={act} find={find} hear={hear}
            drop={(m) => change({ moves: moves.filter((x) => !sameMove(x, m)) })}
            use={() => change({ moves: advice!.moves, adopted: true })} />
          <Note q={q} moves={moves} before={before} now={now} />
        </div>
        <Detail q={q} moves={moves} now={now} id={chosen} act={act} edit={(l) => edit({ ...q, launches: q.launches.map((x) => (x.id === l.id ? l : x)) })} />
      </div>
      <Inputs q={q} edit={edit} />
      <footer>All launches, teams and numbers are invented. The wording check is a first reading. Regulatory decides.</footer>
    </main>
  );
}

function localStorageOrNull(): Storage | null {
  try { return window.localStorage; } catch { return null; }
}
