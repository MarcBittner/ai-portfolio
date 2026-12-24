import { describe, expect, it } from "vitest";
import { SAMPLES } from "../sample/changes";
import { ESTATE } from "../sample/estate";
import { WEEK } from "../sample/history";
import { reviewComment } from "./comment";
import { review } from "./review";
import { suggest } from "./suggest";

const sample = (id: string) => SAMPLES.find((s) => s.id === id)!;
const run = (id: string, text = sample(id).change, estate = ESTATE) => review(estate, text, WEEK, sample(id).needs);
const starts = (r: ReturnType<typeof run>) => r.newRoutes.map((n) => n.start).sort();
const fix = (id: string, label: string) => run(id, sample(id).fixes.find((f) => f.label === label)!.text);

describe("the sample estate", () => {
  it("has one route open before any change: the break-glass user, and it pages", () => {
    const r = review(ESTATE, "", WEEK);
    expect(r.openRoutes.map((o) => o.start)).toEqual(["user:platform-lead"]);
    expect(r.openRoutes[0].seen).toBe(true);
    expect(r.unread).toEqual([]);
    expect(r.notes).toEqual([]);
  });
});

describe("recon job beside the signer", () => {
  it("lets both data engineers and the job itself sign, and nothing pages", () => {
    const r = run("recon");
    expect(starts(r)).toEqual(["sa:treasury/recon", "user:data-dev-1", "user:data-dev-2"]);
    expect(r.newRoutes.every((n) => !n.seen)).toBe(true);
    expect(r.unmet).toEqual([]);
    expect(r.verdict).toBe("block");
  });
  it("is not fixed by pinning the trust, which also stops the job reading the key", () => {
    const r = fix("recon", "Pin the trust back to the signer");
    expect(starts(r)).toEqual(["user:data-dev-1", "user:data-dev-2"]);
    expect(r.unmet.map((c) => c.label)).toEqual(["the recon job can read the public key"]);
  });
  it("is not fixed by a separate role while engineers can create jobs beside the signer", () => {
    const r = fix("recon", "Give the job its own read-only role");
    expect(starts(r)).toEqual(["user:data-dev-1", "user:data-dev-2"]);
    expect(r.unmet).toEqual([]);
  });
  it("is fixed by moving the job out", () => {
    const r = fix("recon", "Move the job to its own namespace");
    expect(r.verdict).toBe("approve");
    expect(r.unmet).toEqual([]);
  });
  it("has a quiet rule for the first step", () => {
    const r = run("recon");
    const route = r.newRoutes.find((n) => n.start === "user:data-dev-1")!;
    const all = suggest(route, WEEK, new Set(["cloudtrail", "k8s-audit", "app"]));
    const best = all[0];
    expect(best).toMatchObject({ hop: 0, noise: 0, fires: true });
    // The attacker becomes the usual subject of the role, so that step cannot be told apart.
    expect(all.find((s) => s.hop === 1)!.fires).toBe(false);
    const after = run("recon", sample("recon").change, `${ESTATE}---\n${best.yaml}`);
    expect(after.newRoutes.find((n) => n.start === "user:data-dev-1")!.seen).toBe(true);
    expect(after.verdict).toBe("block");
  });
});

describe("CI from any branch", () => {
  it("shows the silent way over the signer's image, not the shorter one that pages", () => {
    const r = run("branch");
    expect(starts(r)).toEqual(["user:pay-dev-1", "user:pay-dev-2"]);
    expect(r.newRoutes[0].hops.map((h) => h.how)).toEqual(["push", "oidc", "image", "web-identity", "sign"]);
    expect(r.newRoutes[0].seen).toBe(false);
  });
  it("shows the rewrite of the signer's trust once the silent way is watched", () => {
    const watched = suggest(run("branch").newRoutes[0], WEEK, new Set(["cloudtrail", "github-audit", "app"])).find((s) => s.hop === 2)!;
    expect(watched).toMatchObject({ noise: 4, usable: true });
    const r = run("branch", sample("branch").change, `${ESTATE}---\n${watched.yaml}`);
    expect(r.newRoutes[0].hops.map((h) => h.how)).toEqual(["push", "oidc", "rewrite", "sign"]);
    expect(r.newRoutes[0].seen).toBe(true);
  });
  it("is still open with release branches only, since a writer can make one", () => {
    expect(starts(fix("branch", "Allow release branches only"))).toEqual(["user:pay-dev-1", "user:pay-dev-2"]);
  });
  it("is still open with a role that can push over the image the signer runs", () => {
    const r = fix("branch", "Add a push-only role for branches");
    expect(starts(r)).toEqual(["user:pay-dev-1", "user:pay-dev-2"]);
    expect(r.newRoutes[0].hops.map((h) => h.how)).toEqual(["push", "oidc", "image", "web-identity", "sign"]);
    expect(r.newRoutes[0].seen).toBe(false);
  });
  it("is closed by pushing branch images to their own repository", () => {
    const r = fix("branch", "Push branches to their own image repository");
    expect(r.verdict).toBe("approve");
    expect(r.unmet).toEqual([]);
  });
});

describe("skipping review", () => {
  it("lets a data engineer deploy into treasury", () => {
    const r = run("unblock");
    expect(starts(r)).toEqual(["user:data-dev-1", "user:data-dev-2"]);
    expect(r.newRoutes[0].hops.map((h) => h.how)).toEqual(["merge", "argo-sync", "web-identity", "sign"]);
  });
  it("needs the project fence, not the review, to keep what the team asked for", () => {
    expect(fix("unblock", "Require one review again").unmet).toHaveLength(1);
    const r = fix("unblock", "Keep the project in the data namespace");
    expect(r.verdict).toBe("approve");
    expect(r.unmet).toEqual([]);
  });
});

describe("quieting an alert", () => {
  it("is blocked although it grants nothing", () => {
    const r = run("quiet");
    expect(r.newRoutes).toEqual([]);
    expect(r.blinded.map((b) => b.ruleId)).toEqual(["kms-sign-not-signer"]);
    expect(r.verdict).toBe("block");
  });
  it("can be quiet on drills and still page on the same role otherwise", () => {
    const r = fix("quiet", "Page unless a drill was approved");
    expect(r.ruleNoise["kms-sign-not-signer"]).toBe(0);
    expect(r.blinded).toEqual([]);
    expect(r.verdict).toBe("approve");
    expect(run("quiet", "").ruleNoise["kms-sign-not-signer"]).toBe(6);
  });
});

describe("the harmless change", () => {
  it("is approved", () => {
    const r = run("reports");
    expect(r.verdict).toBe("approve");
    expect(r.changes).toHaveLength(1);
    expect(reviewComment("t", r)).toContain("APPROVE");
  });
});
