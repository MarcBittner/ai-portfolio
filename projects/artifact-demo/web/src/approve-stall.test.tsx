import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import * as apiModule from "./api";
import { baseState, proposal } from "./fixture";
import type { State } from "./types";

let server: State;
let decisionCalls: number;

const setTimeoutMs = (ms: number) => {
  const n = (apiModule as { net?: { timeoutMs: number } }).net;
  if (n) n.timeoutMs = ms;
};

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

const stalls = (signal?: AbortSignal) =>
  new Promise<Response>((_, reject) => signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError"))));

function install(stallFirstDecision: boolean) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      if (path === "/api/state") return json(server);
      if (path === "/api/proposals") {
        server.proposals = [structuredClone(proposal)];
        return json(server.proposals[0], 201);
      }
      if (path === "/api/proposals/p1/recheck") {
        return json({ rules: [], target_cleared: true, new_findings: [], remaining: 1, passed: true });
      }
      if (path === "/api/proposals/p1/decision") {
        decisionCalls += 1;
        if (stallFirstDecision && decisionCalls === 1) return stalls(init?.signal ?? undefined);
        server.proposals[0].status = "approved";
        server.proposals[0].ghost = null;
        server.findings = [];
        server.checkpoints.push({ id: "v2", name: "Approved", reviewer: "Tomas Weiss", finding_id: "x", diff: [], at: "00:00:01 UTC", findings_open: 0 } as never);
        server.bom = { ...server.bom, gate: "open", open_findings: 0 };
        return json(server);
      }
      if (path === "/api/bom/export") return new Response("ref,value\nU1,MCU-32\n", { status: 200 });
      return json({ detail: "unexpected " + path }, 500);
    }),
  );
}

beforeEach(() => {
  server = structuredClone(baseState);
  decisionCalls = 0;
  setTimeoutMs(40);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setTimeoutMs(6000);
});

async function toApprove() {
  render(<App />);
  fireEvent.click(await screen.findByText("U1 has no decoupling capacitor"));
  fireEvent.click(await screen.findByText("Propose a fix"));
  fireEvent.click(await screen.findByText("Re-check"));
  await waitFor(() => expect((screen.getByText("Re-check") as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(await screen.findByText(/3 Review and release/));
  fireEvent.click(await screen.findByText("Sign as Tomas Weiss"));
  return screen.getByText("Approve") as HTMLButtonElement;
}

describe("approve after re-check", () => {
  it("posts the decision, creates checkpoint v2 and unblocks the BOM export", async () => {
    install(false);
    const approve = await toApprove();
    fireEvent.click(approve);
    await waitFor(() => expect(document.body.textContent).toContain("Checkpoint v2 created"));
    expect(decisionCalls).toBe(1);
    await waitFor(() => expect((screen.getByText("Export BOM") as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByText("Export BOM"));
    await waitFor(() => expect(document.querySelector("[data-t=csv]")?.textContent).toContain("ref,value"));
    expect(document.body.textContent).not.toContain("not valid JSON");
  });

  it("recovers when the first decision request never gets an answer", async () => {
    install(true);
    const approve = await toApprove();
    fireEvent.click(approve);
    await waitFor(() => expect(document.body.textContent).toContain("Checkpoint v2 created"), { timeout: 3000 });
    expect(decisionCalls).toBe(2);
    expect((screen.getByText("Reset the board") as HTMLButtonElement).disabled).toBe(false);
  });
});
