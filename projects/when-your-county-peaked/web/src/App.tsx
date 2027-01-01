import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { type Model, YEARS } from "./atlas";
import { Below, share } from "./Below";
import { Card } from "./Card";
import { Picture } from "./Picture";
import { progressAt, scrollFor, TRACK } from "./progress";
import { Search } from "./Search";
import { fullName, n } from "./text";
import { readUrl, type View, writeUrl } from "./url";

export const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const TOUR: { step: number; county?: string; text: string }[] = [
  { step: 0, county: "20089", text: "Jewell County, Kansas now has a ring. Its card says when it was largest." },
  { step: 1, text: "Each county is now a dot, piled over the census when it was largest." },
  { step: 2, text: "Each dot now takes the size of its people. Most are in the last pile." },
  { step: 0, text: "Back on the map. Now type your own county in the box." },
];

export function App({ model }: { model: Model }) {
  const [view, setView] = useState<View>(() => readUrl(model, window.location.search));
  const f = model.atlas.facts;
  const chosen = view.county === null ? null : model.counties[model.index.get(view.county)!];
  const track = useRef<HTMLDivElement>(null);
  const [tour, setTour] = useState<number | null>(null);

  const goTo = useCallback((step: number) => {
    window.scrollTo({ top: scrollFor(step, window.innerHeight), behavior: reducedMotion() ? "auto" : "smooth" });
  }, []);

  // A link with a step in it opens on that shape.
  useLayoutEffect(() => {
    window.history.scrollRestoration = "manual";
    if (view.step) window.scrollTo(0, scrollFor(view.step, window.innerHeight));
    // Only on the first visit.
  }, []);

  useEffect(() => {
    const onScroll = () => {
      const step = Math.round(progressAt(window.scrollY, window.innerHeight));
      setView((v) => (v.step === step ? v : { ...v, step }));
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    window.history.replaceState(null, "", window.location.pathname + writeUrl(view));
  }, [view]);

  const choose = useCallback((i: number) => setView((v) => ({ ...v, county: model.counties[i].fips })), [model]);
  const startOver = () => {
    setTour(null);
    setView({ county: null, step: 0, decade: null, state: null });
    goTo(0);
  };
  const toStop = (k: number) => {
    const { county, step } = TOUR[k];
    setTour(k);
    setView((v) => ({ county: county ?? v.county, step: v.step, decade: null, state: null }));
    goTo(step);
  };
  const changed = Boolean(view.county || view.decade || view.state || view.step);
  const by1950 = share(f.peoplePeakedBy1950, f.people);

  return (
    <main>
      <div className="track" ref={track} style={{ height: `calc(100svh + ${TRACK * 100}svh)` }}>
        <div className={`stage${chosen ? " chosen" : ""}`}>
          <header className="band">
            <div className="says">
              {/* Never hidden from a screen reader: it holds the page's heading. */}
              <div className="say" data-step="0">
                <h1>Most US counties are past their peak. Most Americans don’t live there.</h1>
                <p className="lead">Type your county: see when it had the most people, how many live there now and
                  its rank by people in 2020 among all {n(f.counties)}.</p>
                <p className="gloss">Darker: longer ago. Gray: largest in 2020. Past its peak: it had more in an
                  earlier census, the ten-year headcount. US Census counts, 1900 to 2020.</p>
              </div>
              <div className="say" data-step="1" aria-hidden={view.step !== 1}>
                <h2>Every dot is a county, piled by its largest census</h2>
                <p>{n(f.past)} of {n(f.counties)} counties had more people in an earlier census than in 2020.{" "}
                  {n(f.peakedBy1950)} of them were at their largest in 1950 or before.</p>
              </div>
              <div className="say" data-step="2" aria-hidden={view.step !== 2}>
                <h2>Now each dot is sized by its people in 2020</h2>
                <p>The {n(f.byCensus[YEARS.length - 1])} counties at their largest in 2020 hold{" "}
                  {share(f.peopleAtLargest, f.people)} in 100 Americans. The {n(f.peakedBy1950)} that were largest by
                  1950 hold {by1950} in 100. A dot’s area stands for its people.</p>
              </div>
            </div>
            <div className="controls">
              <Search model={model} onChoose={choose} />
              <div className="row">
                <button className="primary" onClick={() => goTo(view.step === 0 ? 1 : 0)}>
                  {view.step === 0 ? "Line up counties by decade" : "Back to the map"}
                </button>
                <label className="pick">
                  <span className="hidden">Pick a state</span>
                  <select value={view.state ?? ""} onChange={(e) => setView({ ...view, state: e.target.value || null })}>
                    <option value="">Pick a state</option>
                    {model.states.map((s) => <option key={s}>{s}</option>)}
                  </select>
                </label>
                {changed && <button className="link" onClick={startOver}>Start over</button>}
                {!changed && tour === null && <button className="link" onClick={() => toStop(0)}>Take the 4-step tour</button>}
              </div>
              {tour !== null && (
                <div className="tour" role="status">
                  <p>{tour + 1} of {TOUR.length}. {TOUR[tour].text}</p>
                  <button className="link" onClick={() => (tour + 1 < TOUR.length ? toStop(tour + 1) : setTour(null))}>
                    {tour + 1 < TOUR.length ? "Next" : "Close the tour"}
                  </button>
                </div>
              )}
              {chosen && <Card key={chosen.fips} model={model} county={chosen} />}
            </div>
          </header>
          <Picture
            model={model} view={view}
            label={chosen ? fullName(chosen) : ""}
            onChoose={choose}
            onDecade={(decade) => setView({ ...view, decade })}
          />
        </div>
      </div>
      <Below model={model} onChoose={(i) => { choose(i); goTo(0); }} />
    </main>
  );
}
