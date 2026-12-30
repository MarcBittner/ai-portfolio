import { useEffect, useState } from "react";
import { api, type Flags } from "./api";
import Make from "./Make";
import ReplayView from "./ReplayView";

export const SAMPLE = "Make a 60 second video about password safety. Cover phishing. No pricing.";

export type Command = { n: number; name: string };

const TOUR = [
  { tab: "make", run: "plan", title: "Ask for a video", text: "The agent reads the request, calls its tools and plans the scenes. Each scene is listed with its script, voice and picture. The checks compare the plan with what you asked. The length is already off: the live agent is poor at it." },
  { tab: "make", run: "shorter", title: "Change your mind", text: "You say: make it shorter. The live agent plans again from that message and forgets that phishing was asked for. A check turns red." },
  { tab: "make", run: "fix", title: "Fix it and look again", text: "Version B keeps earlier asks, budgets the words and recovers from a failed tool. The same conversation now passes." },
  { tab: "replay", run: "small", title: "One good example proves little", text: "Replay 12 recorded sessions with a change that helps a little. The desk says it cannot tell yet." },
  { tab: "replay", run: "large", title: "Replay enough of them", text: "Now 96 sessions with the full fix, counted pair by pair: how many the change fixed, how many it broke." },
  { tab: "replay", run: "hooks", title: "Catch a harmful change", text: "A sales hook on every scene sounds lively. It puts pricing into videos that ruled it out, so the desk says do not release." },
];

export default function App() {
  const [tab, setTab] = useState("make");
  const [step, setStep] = useState<number | null>(null);
  const [command, setCommand] = useState<Command>({ n: 0, name: "" });
  const [labels, setLabels] = useState<Record<string, string>>({});
  const [candidate, setCandidate] = useState<Flags>({ carry_brief: true, fit_by_words: true, recover: true, punchy_hooks: false });
  const [error, setError] = useState("");

  useEffect(() => { api.flags().then(setLabels, (e) => setError(e.message)); }, []);

  function go(i: number) {
    setStep(i);
    setTab(TOUR[i].tab);
    setCommand((c) => ({ n: c.n + 1, name: TOUR[i].run }));
  }

  return (
    <>
      <header>
        <p className="product">Video request replay desk</p>
        <nav>
          <button className={`tab ${tab === "make" ? "on" : ""}`} onClick={() => setTab("make")}>Make a video plan</button>
          <button className={`tab ${tab === "replay" ? "on" : ""}`} onClick={() => setTab("replay")}>Replay and compare</button>
        </nav>
      </header>
      <main>
        <h1>Did the video agent do what was asked, and is the new version really better?</h1>
        <p className="lead">A small video-planning agent, its tool calls, checks on what it made, and a replay of made-up sessions that compares two versions of it. All data is invented. The agent is plain code: no language model is called and no video is rendered.</p>
        {error && <p className="error" role="alert">{error}</p>}
        {step === null ? (
          <p><button className="main" onClick={() => go(0)}>Start the guided tour</button></p>
        ) : (
          <section className="tour" aria-live="polite">
            <p className="meta">Step {step + 1} of {TOUR.length}</p>
            <h2>{TOUR[step].title}</h2>
            <p>{TOUR[step].text}</p>
            <div className="row">
              <button disabled={step === 0} onClick={() => go(step - 1)}>Back</button>
              {step < TOUR.length - 1
                ? <button className="main" onClick={() => go(step + 1)}>Next step</button>
                : <button className="main" onClick={() => setStep(null)}>Finish the tour</button>}
              <button className="link" onClick={() => setStep(null)}>Close</button>
            </div>
          </section>
        )}
        <div hidden={tab !== "make"}><Make labels={labels} candidate={candidate} command={command} /></div>
        <div hidden={tab !== "replay"}><ReplayView labels={labels} candidate={candidate} setCandidate={setCandidate} command={command} /></div>
      </main>
      <footer>Independent portfolio project. Made-up data; nothing you type is stored.</footer>
    </>
  );
}
