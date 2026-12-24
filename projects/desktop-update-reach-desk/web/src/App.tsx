import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { acceptedLoss, planMove, rehearse, withAppUpdate } from "./core/bridge.ts";
import { correctFeed, withFeed } from "./core/feed.ts";
import { parseInstalled } from "./core/installed.ts";
import { judge } from "./core/judge.ts";
import { readRelease } from "./core/release.ts";
import { asText, macSteps, winSteps } from "./core/runbook.ts";
import { fetchSample, SAMPLE_DAY, SAMPLE_INSTALLED, SAMPLE_OLD_CERT_UNTIL, SAMPLES } from "./core/samples.ts";
import type { Build, Platform, Release, ReleaseFile } from "./core/types.ts";
import { save } from "./files.ts";
import { FolderButton } from "./FolderButton.tsx";
import { Installed } from "./Installed.tsx";
import { Lane } from "./Lane.tsx";
import { WayOut } from "./WayOut.tsx";

const sampleGroups = () => parseInstalled(SAMPLE_INSTALLED).groups;
const START = { day: SAMPLE_DAY, oldCertUntil: SAMPLE_OLD_CERT_UNTIL, secondAddress: true, maxLeft: 10 };
const today = () => new Date().toISOString().slice(0, 10);

export function App() {
  const [source, setSource] = useState<string>(SAMPLES[0].id);
  const [folder, setFolder] = useState<string | null>(null);
  const [release, setRelease] = useState<Release | null>(null);
  const [asRead, setAsRead] = useState<Release | null>(null);
  const [bridge, setBridge] = useState<Build | null>(null);
  const [oldAddress, setOldAddress] = useState("");
  const [groups, setGroups] = useState(sampleGroups);
  const [ownGroups, setOwnGroups] = useState(false);
  const [inputs, setInputs] = useState(START);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const turn = useRef(0);

  const task = useCallback(async (label: string, work: () => Promise<() => void>) => {
    const mine = ++turn.current;
    setBusy(label);
    setError("");
    try {
      const apply = await work();
      // A slower, older request must not overwrite what the reader chose since.
      if (mine === turn.current) apply();
    } catch (problem) {
      if (mine === turn.current) setError((problem as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, []);

  const show = useCallback((next: Release) => {
    setRelease(next);
    setAsRead(next);
    setOldAddress(next.win?.appUpdate?.url ?? "");
  }, []);

  const loadSample = useCallback((id: string) => task("Reading the sample release", async () => {
    const next = await readRelease(await fetchSample(id));
    return () => { show(next); setSource(id); setFolder(null); setBridge(null); setInputs(START); };
  }), [show, task]);

  const reset = useCallback(() => {
    setGroups(sampleGroups());
    setOwnGroups(false);
    void loadSample(SAMPLES[0].id);
  }, [loadSample]);

  const loadFolder = (path: string, files: ReleaseFile[]) => task(`Checking ${path}`, async () => {
    const next = await readRelease(files);
    return () => {
      show(next); setSource("own"); setFolder(path); setBridge(null);
      setInputs((i) => (source === "own" ? i : { ...i, day: today(), oldCertUntil: today() }));
    };
  });

  const loadBridge = (files: ReleaseFile[]) => task("Checking the bridge folder", async () => {
    const next = (await readRelease(files)).win;
    if (!next) throw new Error("The bridge folder has no Windows build: it needs latest.yml and an .exe.");
    return () => setBridge(next);
  });

  const loadSampleBridge = () => task("Reading the bridge build", async () => {
    const [step, rebuilt] = await Promise.all(["bridge", "rebuilt"].map(async (id) => readRelease(await fetchSample(id))));
    // The samples are built for the second address. With one address only, both name the one in use today.
    const fit = (build: Build) => (inputs.secondAddress ? build : withAppUpdate(build, build.appUpdateText!.replace("/win-2", "/win")));
    return () => {
      const win = fit(rebuilt!.win!);
      setBridge(fit(step!.win!));
      setRelease((r) => ({ win, mac: r?.mac ?? null }));
      setAsRead((r) => ({ win, mac: r?.mac ?? null }));
    };
  });

  useEffect(() => { void loadSample(SAMPLES[0].id); }, [loadSample]);
  useEffect(() => {
    window.desk?.onReleaseChange((files) => void task("The folder changed, checking again", async () => {
      const next = await readRelease(files);
      return () => { setRelease(next); setAsRead(next); };
    }));
  }, [task]);

  const view = useMemo(() => {
    if (!release) return null;
    const { win, mac } = release;
    const winJudged = win && judge(win, groups, inputs.day);
    const macJudged = mac && judge(mac, groups, inputs.day);
    // Looks past a wrong hash, so that the lockout is planned for before the feed is repaired.
    const locked = win ? judge(withFeed(win, correctFeed(win).text), groups, inputs.day).groups
      .filter((g) => g.outcome.kind === "locked").map((g) => g.group) : [];
    const plan = locked.length && win?.feed ? planMove(locked, win.feed.version, inputs, bridge) : null;
    const waitDays = plan?.routes.find((r) => r.id === "wait")?.days ?? 0;
    const rehearsal = bridge && win ? rehearse(bridge, win, groups, inputs.day, oldAddress, waitDays, inputs) : null;
    const steps = [
      ...(win && winJudged ? [winSteps(win, winJudged, bridge && rehearsal ? { build: bridge, rehearsal, oldAddress } : null, plan)] : []),
      ...(mac && macJudged ? [macSteps(mac, macJudged)] : []),
    ];
    const loss = winJudged && !bridge ? acceptedLoss(winJudged, plan) : 0;
    return { loss, winJudged, macJudged, plan, rehearsal, steps };
  }, [release, groups, inputs, bridge, oldAddress]);

  const editFeed = (platform: Platform, text: string) =>
    setRelease((r) => (r?.[platform] ? { ...r, [platform]: withFeed(r[platform]!, text) } : r));

  const version = release?.win?.feed?.version || release?.mac?.feed?.version || "this release";
  const stepsText = view ? asText(view.steps) : "";
  const copy = () => navigator.clipboard.writeText(stepsText).then(() => setCopied("Copied"), () => setCopied("The browser refused. Use Save steps."));

  return (
    <>
      <header className="bar">
        <strong>Desktop update reach desk</strong>
        <div className="bar-tools">
          <label>
            Sample release
            <select value={source} onChange={(e) => void loadSample(e.target.value)}>
              {source === "own" && <option value="own" disabled>Your folder: {folder}</option>}
              {SAMPLES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
          </label>
          <FolderButton kind="release" label="Open release folder" onFiles={loadFolder} onError={setError} />
          <button type="button" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main>
        <h1>Who gets {version}, and who is stranded?</h1>
        <p className="lead">
          For small teams that ship an Electron app to Windows and macOS. It checks a release before you upload it and shows which
          installed copies would update.{source !== "own" && view && !bridge && !view.loss && !(view.winJudged?.go && view.macJudged?.go) && <> A sample release is open. Start with the blue button, or open your own <code>dist</code> folder.</>}
        </p>
        <p className="status" role="status">{busy && `${busy}…`}</p>
        {error && <p className="error" role="alert">{error}</p>}
        {source === "own" && !ownGroups && (
          <p className="note">These are your files, but the installed copies are still the sample list. <a href="#installed">Enter your own</a> before you trust the numbers.</p>
        )}
        {release && view && (
          <>
            <div className="lanes">
              <Lane platform="win" build={release.win} asRead={asRead?.win ?? null} judged={view.winJudged} total={groups}
                rehearsal={view.rehearsal} loss={view.loss} wayOut={!bridge && view.plan !== null} bridgeVersion={bridge?.feed?.version ?? null} onFeed={(t) => editFeed("win", t)} />
              <Lane platform="mac" build={release.mac} asRead={asRead?.mac ?? null} judged={view.macJudged} total={groups}
                rehearsal={null} loss={0} wayOut={false} bridgeVersion={null} onFeed={(t) => editFeed("mac", t)} />
            </div>
            {(view.plan || bridge) && (
              <WayOut plan={view.plan} inputs={inputs} onInputs={setInputs} bridge={bridge} rehearsal={view.rehearsal}
                oldAddress={oldAddress} onOldAddress={setOldAddress}
                sample={source === "signed-by-hand"} onSampleBridge={() => void loadSampleBridge()}
                onBridgeFiles={(_path, files) => void loadBridge(files)} onError={setError}
                onAppUpdate={(text) => setBridge((b) => b && withAppUpdate(b, text))} onDropBridge={() => setBridge(null)} />
            )}
            <section aria-labelledby="steps">
              <h2 id="steps">Release steps for this state</h2>
              <div className="steps">
                {view.steps.map((s) => (
                  <div key={s.title}>
                    <h3>{s.title}</h3>
                    <ol>{s.steps.map((step) => <li key={step}>{step}</li>)}</ol>
                  </div>
                ))}
              </div>
              <div className="row">
                <button type="button" onClick={() => void copy()}>Copy steps</button>
                <button type="button" onClick={() => save("release-steps.txt", stepsText)}>Save steps</button>
                <span role="status">{copied}</span>
              </div>
            </section>
          </>
        )}
        <Installed groups={groups} day={inputs.day} onDay={(day) => setInputs((i) => ({ ...i, day }))}
          onChange={(next) => { setGroups(next); setOwnGroups(true); }} />
        <footer>
          All releases, companies and numbers in the samples are invented. The sample installers are real signed files that install nothing.
          Your own files are read in this browser and never sent.
        </footer>
      </main>
    </>
  );
}
