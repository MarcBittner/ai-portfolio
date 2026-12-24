import { useEffect, useMemo, useState } from "react";
import { Decide, type Said } from "./Decide";
import { Detail } from "./Detail";
import { Grid } from "./Grid";
import { Inputs, OwnQuarter } from "./Inputs";
import { Note } from "./Note";
import { advise, holdsUntil, type Advice } from "./model/advise";
import { newsFor, type News } from "./model/news";
import { plural, run, sameMove } from "./model/plan";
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
    if (e.ok) change({ moves: [...moves, m] }, { ok: !e.worse, title: moveText(q, m), text: e.text });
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
      text: `${then.shipped === now.shipped ? `The number of launches that ship stays at ${now.shipped}` : `${plural(now.shipped, "launch")} would have shipped, now ${then.shipped || "none"}`}. ${
        then.helped === now.helped ? `Members helped a month stay at ${num(now.helped)}` : `Members helped a month: ${num(now.helped)} to ${num(then.helped)}`}.`,
    });
  };
  const use = () => change({ moves: advice!.moves, adopted: true }, {
    ok: true, title: "Plan in use",
    text: `${plural(advice!.result.shipped, "launch")} will ship and ${num(advice!.result.helped)} members are helped a month. Now see if it survives a surprise, below.`,
  });
  const choose = (id: string) => {
    setPicked(id);
    // On a narrow screen the detail is far under the grid.
    if (window.matchMedia("(max-width: 900px)").matches) document.getElementById("detail")?.scrollIntoView({ block: "start" });
  };
  const reset = () => { setS(start()); setAdvice(null); setSaid(null); setOwn(false); setPicked("Postpartum recovery view"); };

  return (
    <main>
      <header>
        <p className="brand">Women's health quarter planner</p>
        <div className="row"><button onClick={() => setOwn(!own)} aria-expanded={own}>Use my own quarter</button><button onClick={reset}>Reset sample data</button></div>
      </header>
      {own && <OwnQuarter q={q} close={() => setOwn(false)} load={(quarter) => { change({ quarter, moves: [], heard: [], adopted: false }); setOwn(false); }} />}
      <div className="top">
        <div>
          <p className="intro">For the engineering leader of women's health features: which launches make the quarter, what the others wait for, and the few changes that help most members.</p>
          <h1>{head.main}</h1><p>{head.sub}</p>
          {!moves.length && !advice && <p><button className="primary" disabled={busy} onClick={find}>{busy ? "Trying the combinations" : "Find the best plan"}</button></p>}
        </div>
        <div className="figure"><strong>{num(now.helped)}</strong><span>members helped a month by launches in the quarter{moves.length > 0 && `, ${num(before.helped)} with no change`}</span></div>
      </div>
      <Grid q={q} before={before} now={now} chosen={chosen} choose={choose} />
      <div className="two">
        <div>
          <Decide q={q} moves={moves} now={now} said={said} advice={advice} busy={busy} holds={holds} news={newsFor(q)} heard={heard} repairing={repairing}
            act={act} find={find} hear={hear}
            drop={(m) => change({ moves: moves.filter((x) => !sameMove(x, m)) })}
            use={use} />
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
