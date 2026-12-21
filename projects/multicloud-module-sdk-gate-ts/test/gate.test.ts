import { describe, expect, it } from "vitest";
import { noteAccepted } from "../src/agent";
import { draftFix } from "../src/fix";
import { handleRpc } from "../src/mcp";
import { runPipeline } from "../src/pipeline";
import { requiredFor } from "../src/rules";
import { byId, BASE } from "../src/spec";
import { nextVersion } from "../src/semver";

const pipe = (id: string, fixed = false) => {
  const c = byId(id)!;
  return runPipeline(fixed ? draftFix(c).fixed : c);
};
const rules = (id: string) => runPipeline(byId(id)!).stages.flatMap((s) => s.findings.map((f) => f.rule));

describe("pipeline", () => {
  it("passes an additive optional input and stops at a manual release", () => {
    const p = pipe("c1");
    expect(p.status).toBe("ready");
    expect(p.stages.at(-1)?.status).toBe("manual");
    expect(p.nextVersion).toBe("1.3.0");
  });
  it("blocks a rename declared as minor on the semver job", () => {
    expect(rules("c2")).toEqual(["SEMVER"]);
    expect(requiredFor(byId("c2")!)).toBe("major");
  });
  it("blocks a public default, and skips the release job", () => {
    const p = pipe("c3");
    expect(p.stages.find((s) => s.job === "policy-gate")?.status).toBe("failed");
    expect(p.stages.at(-1)?.status).toBe("skipped");
    expect(rules("c3")).toContain("SEC-PUBLIC");
  });
  it("finds the missing Azure mapping and the breaking required input", () => {
    expect(rules("c4")).toContain("PARITY");
    expect(requiredFor(byId("c4")!)).toBe("major");
  });
  it("accepts an intentional major release", () => {
    expect(pipe("c6").status).toBe("ready");
    expect(pipe("c6").nextVersion).toBe("2.0.0");
  });
});

describe("drafted fix is verified by running the pipeline again", () => {
  it.each(["c2", "c3", "c4", "c5"])("%s is ready after the fix", (id) => {
    const f = draftFix(byId(id)!);
    expect(f.edits.length).toBeGreaterThan(0);
    expect(pipe(id, true).status).toBe("ready");
  });
  it("makes a new required input optional, which is a minor release", () => {
    const f = draftFix(byId("c4")!).fixed;
    expect(f.spec.inputs.kms_key_id.required).toBe(false);
    expect(requiredFor(f)).toBe("minor");
  });
  it("leaves a ready change alone", () => {
    expect(draftFix(byId("c1")!).edits).toEqual([]);
  });
});

describe("semver", () => {
  it("computes the next version", () => {
    expect(nextVersion(BASE.version, "patch")).toBe("1.2.1");
    expect(nextVersion(BASE.version, "major")).toBe("2.0.0");
  });
});

describe("MCP endpoint", () => {
  it("lists tools and runs one", () => {
    const list: any = handleRpc({ jsonrpc: "2.0", id: 1, method: "tools/list" });
    expect(list.result.tools.map((t: any) => t.name)).toContain("run_pipeline");
    const out: any = handleRpc({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "check_policy", arguments: { change_id: "c3" } } });
    expect(out.result.structuredContent.findings.map((f: any) => f.rule)).toContain("SEC-PUBLIC");
  });
  it("reports an unknown change as a tool error and an unknown method as a JSON-RPC error", () => {
    const bad: any = handleRpc({ jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "run_pipeline", arguments: { change_id: "zz" } } });
    expect(bad.result.isError).toBe(true);
    expect((handleRpc({ jsonrpc: "2.0", id: 4, method: "nope" }) as any).error.code).toBe(-32601);
  });
});

describe("model note check", () => {
  it("rejects a note that calls a blocked change safe", () => {
    expect(noteAccepted("This is safe to merge as a major release.", "failed", "major")).toBe(false);
  });
  it("rejects a note that omits the version bump", () => {
    expect(noteAccepted("The change is fine after the drafted fix was applied.", "ready", "major")).toBe(false);
  });
  it("accepts a plain note that names the bump", () => {
    expect(noteAccepted("The fix restores the private default; this is a patch release.", "ready", "patch")).toBe(true);
  });
});
