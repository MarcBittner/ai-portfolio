import { useEffect, useRef, useState } from "react";
import { getAnswer, getSample, Refused } from "./api.ts";
import { counts, Draft } from "./Draft.tsx";
import { FilesPage } from "./FilesPage.tsx";
import { Rollout, Rules, type Way } from "./Plan.tsx";
import type { Answer, Fault, Files, Key, Sample } from "./types.ts";
import { headline, plural } from "./words.ts";

const KEPT = "default-deny-files", TYPED = "default-deny-typed";
const same = (a: Files, b: Files) => (Object.keys(b) as Key[]).every((k) => a[k] === b[k]);

function kept(key: string): Files | null {
  try { return JSON.parse(sessionStorage.getItem(key) ?? "null"); } catch { return null; }
}
function keep(key: string, f: Files | null) {
  try { f ? sessionStorage.setItem(key, JSON.stringify(f)) : sessionStorage.removeItem(key); } catch { /* A full or blocked store only costs the reload. */ }
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [files, setFiles] = useState<Files | null>(null);
  const [a, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [faults, setFaults] = useState<Fault[]>([]);
  const [typed, setTyped] = useState<Files | null>(null);
  const [busy, setBusy] = useState(true);
  const [wrote, setWrote] = useState(false);
  const [way, setWay] = useState<Way | null>(null);
  const [page, setPage] = useState(location.hash === "#files" ? "files" : "check");
  const turn = useRef(0);

  function type(f: Files | null) { setTyped(f); keep(TYPED, f); }

  async function check(next: Files, from: Sample, opening = false) {
    const mine = ++turn.current;
    setBusy(true); setError(""); setFaults([]);
    try {
      const got = await getAnswer(next);
      if (mine !== turn.current) return;
      setFiles(next); setAnswer(got); setWrote(false); setWay(null);
      keep(KEPT, same(next, from.files) ? null : next);
      if (opening) return;
      type(null);
      if (location.hash === "#files") location.hash = "";
      window.scrollTo(0, 0);
    } catch (e) {
      if (mine !== turn.current) return;
      setError(e instanceof Error ? e.message : "Something went wrong. Try again.");
      setFaults(e instanceof Refused ? e.faults : []);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }

  async function start() {
    setBusy(true); setError("");
    try {
      const s = await getSample();
      const whole = (f: Files | null) => (f && Object.keys(s.files).every((k) => typeof f[k as Key] === "string") ? f : null);
      const next = whole(kept(KEPT)) ?? s.files, unchecked = whole(kept(TYPED));
      setSample(s); setFiles(next); setTyped(unchecked);
      await check(next, s, true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong. Try again."); setBusy(false);
    }
  }

  useEffect(() => {
    void start();
    const turnPage = () => { setPage(location.hash === "#files" ? "files" : "check"); setError(""); setFaults([]); };
    window.addEventListener("hashchange", turnPage);
    return () => window.removeEventListener("hashchange", turnPage);
  }, []);

  const jump = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }));
  const own = sample && files && !same(files, sample.files);
  const n = a && counts(a);

  return (
    <>
      <header className="top">
        <a className="mark" href="#">Default deny planner</a>
        <nav aria-label="Pages">
          <a href="#" aria-current={page === "check" ? "page" : undefined}>Result</a>
          <a href="#files" aria-current={page === "files" ? "page" : undefined}>Your files</a>
          <button className="plain" disabled={!sample || busy} onClick={() => sample && void check(sample.files, sample)}>Reset sample data</button>
        </nav>
      </header>
      {page === "files" && sample && files ? <FilesPage mine={typed ?? files} type={type} unchecked={typed !== null && !same(typed, files)} names={sample.names} faults={faults} error={error} busy={busy} check={(f) => void check(f, sample)} />
        : !a || !n || !sample || !files ? (
          <main><section><h1>{error || "Checking the cluster's files"}</h1>
            {error && <p><button className="main" onClick={() => void start()}>Try again</button></p>}
            {faults.map((f, i) => <p key={i}>{f.name}, line {f.line}: {f.text}</p>)}</section></main>
        ) : (
          <main aria-busy={busy}>
            <section className="brief">
              <p className="for">For the team that hardens a Slurm cluster: test host firewall rules on paper before they cut running jobs.</p>
              <h1>{headline(a)}</h1>
              <p className="lead">{own ? "Your" : "The sample"} draft sets the host firewalls of {plural(a.hosts.controller, "controller")}, {plural(a.hosts.login, "login host")} and {plural(a.hosts.compute, "compute node")} to default deny.
                {" "}{n.shut ? <>It stops <b>{n.shut} of {n.all} connections</b> that jobs and services need</> : <>All {n.all} connections that jobs and services need get through</>}{n.wide ? <>, and leaves <b>{plural(n.wide, "rule")} open to the whole network</b>.</> : "."}</p>
              {error && <p className="bad" role="alert">{error}</p>}
              <div className="actions">
                <button className="main" onClick={() => { setWrote(true); jump("rules"); }}>Write rules that fit</button>
                <a href="#files">Check your own files</a>
              </div>
            </section>
            <Draft key={JSON.stringify(files).length + headline(a)} a={a} files={files} names={sample.names} />
            {wrote ? <>
              <Rules a={a} names={sample.names} way={way} />
              <Rollout a={a} way={way} choose={setWay} />
            </> : <section><p><button className="main" onClick={() => { setWrote(true); jump("rules"); }}>Write rules that fit</button></p></section>}
            <footer>
              <p>This checks new IPv4 connections against the input rules. Traffic over RDMA does not pass the host firewall, so it is neither checked nor stopped here.</p>
              <p>{own ? "These are your files. The server does not keep them." : "The sample cluster, its hosts and its jobs are invented."}</p>
            </footer>
          </main>
        )}
    </>
  );
}
