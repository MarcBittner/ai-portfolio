import { useCallback, useEffect, useState } from "react";
import { post } from "./api";
import Checks from "./Checks";
import MapView from "./MapView";
import type { MapData } from "./model";
import OwnFile from "./OwnFile";
import { useData, Wait } from "./parts";
import TakeAway from "./TakeAway";
import TypeView from "./TypeView";

type Route = { view: "map" | "type" | "own" | "take" | "checks"; slug: string; type: string };

function parse(): Route {
  const [view, slug, type] = location.hash.replace(/^#\/?/, "").split("/");
  const known = ["map", "type", "own", "take", "checks"] as const;
  return { view: known.find((k) => k === view) ?? "map", slug: slug === "nydfs" ? "nydfs" : "dmhc", type: type ? decodeURIComponent(type) : "" };
}

const go = (view: Route["view"], slug: string, type = "") => {
  location.hash = `/${view}/${slug}${type ? `/${encodeURIComponent(type)}` : ""}`;
};

const TOUR: { view: Route["view"]; type?: string; at: string; title: string; text: string }[] = [
  { view: "map", at: "answer", title: "The answer first", text: "Per kind of case. Today no kind has earned an AI the right to run alone, and one needs no AI at all. The test cases were never used to find a rule." },
  { view: "type", type: "Pharmacy / Weight Control", at: "verdict", title: "A near miss", text: "Weight-loss drugs: the rule is right almost every time, but it does not yet prove it beats approving everything. So a person still decides." },
  { view: "type", type: "Pharmacy / Weight Control", at: "rule", title: "The rule and every mistake", text: "Plain conditions, with each later case it got wrong listed underneath." },
  { view: "type", type: "Pharmacy / Weight Control", at: "shortcut", title: "Block the shortcut", text: "Press “approve every case”. It is right about nine times in ten, and the gate still refuses it." },
  { view: "type", type: "Pharmacy / Weight Control", at: "ask", title: "Ask the expert", text: "Use the example answer, then propose. The model picks or writes one condition, it is replayed, and the run waits for you." },
  { view: "own", at: "own", title: "Your file, not ours", text: "Press “Try a generated warranty export”. You say what each decision value means, then it is scored." },
  { view: "checks", at: "fixed", title: "What was fixed, and what was seen", text: "The target and the split were written down first. What had already been seen is listed too." },
  { view: "take", at: "mcp", title: "Hand it to their agent", text: "Press the button, then try to make it deny. The agent only ever gets approve or route to a person." },
];

export default function App() {
  const [route, setRoute] = useState(parse);
  const [step, setStep] = useState(-1);
  const [shut, setShut] = useState(false);
  const { data: map, error } = useData<MapData>(`/api/map/${route.slug}`);

  useEffect(() => {
    const on = () => setRoute(parse());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    if (step < 0) window.scrollTo(0, 0);
  }, [route.view, route.type, route.slug, step]);

  useEffect(() => {
    if (step < 0) return;
    const { at } = TOUR[step];
    let tries = 0;
    let found: Element | null = null;
    const timer = setInterval(() => {
      found = document.querySelector(`[data-tour="${at}"]`);
      if (found) {
        found.classList.add("spot");
        found.scrollIntoView({ block: "start" });
      }
      if (found || ++tries > 50) clearInterval(timer);
    }, 100);
    return () => {
      clearInterval(timer);
      found?.classList.remove("spot");
    };
  }, [step]);

  const tourTo = useCallback((n: number) => {
    setStep(n);
    if (n >= 0) go(TOUR[n].view, "dmhc", TOUR[n].type);
  }, []);

  const reset = () => post("/api/reset", {}).then(() => location.assign(`${location.pathname}#/map/dmhc`)).then(() => location.reload());
  const open = (t: string) => go("type", route.slug, t);
  const nav: [Route["view"], string][] = [["map", "Map"], ["own", "Your file"], ["take", "Take away"], ["checks", "How we checked"]];

  return (
    <>
      <header>
        <a className="brand" href="#/map/dmhc">Leeway</a>
        <nav aria-label="Views">
          {nav.map(([v, label]) => (
            <a key={v} href={`#/${v}/${route.slug}`} aria-current={route.view === v || (v === "map" && route.view === "type") ? "page" : undefined}>
              {label}
            </a>
          ))}
        </nav>
        <div className="tools">
          <label>
            <span className="sr">Data</span>
            <select value={route.slug} onChange={(e) => go("map", e.target.value)}>
              <option value="dmhc">California reviews</option>
              <option value="nydfs">New York appeals</option>
            </select>
          </label>
          <button onClick={() => tourTo(0)}>Tour</button>
          <button onClick={reset}>Reset</button>
        </div>
      </header>
      <main className={step >= 0 ? "touring" : ""}>
        {route.view === "own" ? <OwnFile /> : route.view === "take" ? <TakeAway slug={route.slug} /> : route.view === "checks" ? <Checks /> : route.view === "type" && route.type ? (
          <TypeView key={`${route.slug}/${route.type}`} slug={route.slug} name={route.type} back={() => go("map", route.slug)} />
        ) : map ? (
          <MapView map={map} open={open} tour={() => tourTo(0)} />
        ) : (
          <Wait error={error} />
        )}
      </main>
      <footer>
        All businesses and people in the generated example are invented. The review data is public and real, and is not republished here.
      </footer>
      {step >= 0 && (
        <aside className={`tour${shut ? " shut" : ""}`} aria-label="Guided tour">
          <div className="muted">Step {step + 1} of {TOUR.length}</div>
          <strong>{TOUR[step].title}</strong>
          <p>{TOUR[step].text}</p>
          <div className="actions">
            <button disabled={step === 0} onClick={() => tourTo(step - 1)}>Back</button>
            {step < TOUR.length - 1 ? <button className="primary" onClick={() => tourTo(step + 1)}>Next</button> : <button className="primary" onClick={() => tourTo(-1)}>Finish</button>}
            <button onClick={() => tourTo(-1)}>Close</button>
            <button className="collapse" aria-expanded={!shut} onClick={() => setShut(!shut)}>{shut ? "Show text" : "Hide text"}</button>
          </div>
        </aside>
      )}
    </>
  );
}
