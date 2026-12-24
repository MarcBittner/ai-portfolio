import type { Judgement } from "./judge.ts";
import type { MovePlan, Rehearsal } from "./bridge.ts";
import type { Build } from "./types.ts";

export interface Steps {
  title: string;
  steps: string[];
}

const packages = (build: Build) =>
  (build.feed?.files ?? []).flatMap((f) => {
    const disk = build.files.find((d) => d.name === f.url || d.name.replaceAll(" ", "-") === f.url);
    return disk ? [disk.name, ...(disk.blockmapBytes === disk.size ? [`${disk.name}.blockmap`] : [])] : [];
  }).join(", ");

const oldest = (j: Judgement) => j.groups.find((g) => g.outcome.kind === "updates" || g.outcome.kind === "locked")?.group.version ?? "an older version";

/** The order of work for the state on screen. A held platform gets its reasons, not a list to follow. */
export function macSteps(build: Build, j: Judgement): Steps {
  if (!j.go) return { title: "macOS: do not publish", steps: reasons(j) };
  return {
    title: `macOS ${j.version}: publish`,
    steps: [
      `Upload ${packages(build)}.`,
      `Then upload ${build.feedName}. It goes last: installed copies read it the moment it is there.`,
      `On a Mac with ${oldest(j)} installed, open the app and let it update to ${j.version}.`,
    ],
  };
}

function reasons(j: Judgement): string[] {
  const blocked = j.checks.filter((c) => c.status === "block" && c.line !== "Not reached").map((c) => `${c.line}. ${c.detail}`);
  return blocked.length ? blocked : j.groups.filter((g) => ["refuses", "locked", "breaks"].includes(g.outcome.kind)).map((g) => g.outcome.why);
}

export function winSteps(build: Build, j: Judgement, bridge: { build: Build; rehearsal: Rehearsal; plan: MovePlan | null; oldAddress: string } | null): Steps {
  const signer = build.files.find((f) => f.win)?.win?.signature.subject.CN ?? "?";
  const verify = (version: string, name: string) =>
    `On a real Windows machine run Get-AuthenticodeSignature on the ${version} installer. Expect Status Valid and CN=${name}. This desk cannot check the chain of trust.`;
  if (bridge) {
    const { rehearsal, oldAddress } = bridge;
    const step = bridge.build.feed?.version ?? "?";
    if (!rehearsal.go) {
      const failed = rehearsal.groups.map((g) => (g.second ?? g.first)).find((o) => ["refuses", "locked", "breaks"].includes(o.kind));
      return { title: "Windows: do not publish", steps: [rehearsal.problem ?? failed?.why ?? "The rehearsal did not reach the release."] };
    }
    const bridgeSigner = bridge.build.files.find((f) => f.win)?.win?.signature.subject.CN ?? "?";
    const trial = `Install ${oldest(j)} on that machine and let it update twice: first to ${step}, then to ${j.version}.`;
    if (rehearsal.sameAddress) {
      const days = bridge.plan?.routes.find((r) => r.id === "wait")?.days ?? 0;
      return {
        title: `Windows: ${step}, wait ${days} days, then ${j.version}`,
        steps: [
          verify(step, bridgeSigner), `Upload ${packages(bridge.build)} to ${oldAddress}, then its latest.yml.`,
          `Wait ${days} days. Do not publish anything else for Windows in that time.`, verify(j.version, signer),
          `Upload ${packages(build)} to ${oldAddress}, then its latest.yml.`, trial,
        ],
      };
    }
    return {
      title: `Windows: ${j.version} at the new address, then ${step} at the old one`,
      steps: [
        `${verify(step, bridgeSigner)} Then the same for ${j.version}, with CN=${signer}.`,
        `Upload ${packages(build)} to ${build.appUpdate?.url}, then its latest.yml. Nobody reads this address yet.`,
        `Upload ${packages(bridge.build)} to ${oldAddress}, then its latest.yml. Now copies start to move.`,
        `Freeze ${oldAddress}. Never replace or delete those files: a copy opened next year still needs them.`,
        trial,
      ],
    };
  }
  if (!j.go) return { title: "Windows: do not publish", steps: reasons(j) };
  return {
    title: `Windows ${j.version}: publish`,
    steps: [
      verify(j.version, signer), `Upload ${packages(build)}.`,
      `Then upload ${build.feedName}. It goes last: installed copies read it the moment it is there.`,
      `On that machine install ${oldest(j)}, open it and let it update to ${j.version}.`,
    ],
  };
}

export const asText = (all: Steps[]) =>
  all.map((s) => `${s.title}\n${s.steps.map((step, i) => `${i + 1}. ${step}`).join("\n")}`).join("\n\n") + "\n";
