import type { Report } from "./types";

type Answer = { report?: string; error?: string };
type Gate = (plan: string, fleet: string, now: string) => Answer;

declare global {
  // Set by the WebAssembly module once it runs.
  var keygateCheck: Gate | undefined;
  var Go: (new () => { importObject: WebAssembly.Imports; run(i: WebAssembly.Instance): Promise<void> }) | undefined;
}

let loading: Promise<Gate> | undefined;

async function load(): Promise<Gate> {
  if (!globalThis.Go) {
    await new Promise<void>((done, fail) => {
      const s = document.createElement("script");
      s.src = "/wasm_exec.js";
      s.onload = () => done();
      s.onerror = () => fail(new Error("The checker could not be loaded."));
      document.head.append(s);
    });
  }
  const res = await fetch("/keygate.wasm");
  if (!res.ok) throw new Error("The checker could not be loaded.");
  const go = new globalThis.Go!();
  const { instance } = await WebAssembly.instantiate(await res.arrayBuffer(), go.importObject);
  void go.run(instance);
  if (!globalThis.keygateCheck) throw new Error("The checker did not start.");
  return globalThis.keygateCheck;
}

/** Runs the Go gate in this tab. The plan is handed to it as a string and goes nowhere else. */
export async function checkPlan(plan: string, fleet: string, now: string): Promise<Report> {
  loading ??= load().catch((e) => {
    loading = undefined;
    throw e;
  });
  const answer = (await loading)(plan, fleet, now);
  if (answer.error !== undefined || answer.report === undefined) throw new Error(answer.error ?? "No answer.");
  return JSON.parse(answer.report) as Report;
}

/** The time written in the first line of a fleet list, for judging a sample as of its own day. */
export function asOf(fleet: string): string | undefined {
  return /^# as of (\S+)/.exec(fleet)?.[1];
}
