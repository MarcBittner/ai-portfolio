import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { EMPTY } from "./draft";
import { Verdict } from "./Verdict";
import type { Decision, Result } from "./types";

const decision = (version: string, status: Decision["status"]): Decision =>
  ({ version, kind: "major", status, auto: [], held: [], blocked: [], reasons: [] });

function text(version: string, status: Decision["status"], missing: boolean) {
  const d = decision(version, status);
  const result = {
    current_version: "3.2.0", decision: d, options: [d], workspaces: [], notes: "",
    fix: {
      module: "", module_count: missing ? 2 : 0, workspaces: missing ? { a: "", b: "" } : {},
      workspace_count: missing ? 3 : 0, by_hand: [], destroys_before: 27, destroys_after: 1,
    },
  } as unknown as Result;
  return renderToStaticMarkup(<Verdict draft={EMPTY} result={result} change={() => {}} waiting={false} />);
}

describe("the names the README tells a reader to press or look for", () => {
  it("offers the missing blocks", () => {
    expect(text("3.3.0", "stop", true)).toContain("Do not publish 3.3.0");
    expect(text("3.3.0", "stop", true)).toContain("Add 2 moved blocks to the module");
    expect(text("3.3.0", "stop", true)).toContain("Add 3 moved blocks to 2 workspaces");
  });
  it("says what may go out", () => {
    expect(text("4.0.0", "hold", false)).toContain("Publish, with a hold: 4.0.0");
    expect(text("4.0.0", "stop", false)).toContain("Do not publish 4.0.0");
  });
});
