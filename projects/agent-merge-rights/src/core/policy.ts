import type { PartReport, Rule } from "./rights.ts";

export type Right = "agents" | "person";
export type Category = "CI" | "infrastructure" | "secrets" | "payments" | "rights" | "added by you";

export interface PolicyPart {
  path: string;
  right: Right;
  why: string;
  caught: number;
  tried: number;
}

export interface Policy {
  version: 1;
  measured: string;
  rule: Rule;
  /** Logins of coding agents. `*` stands for any text. */
  agents: string[];
  /** Folders whose direct subfolders are parts. */
  partFolders: string[];
  parts: Record<string, PolicyPart>;
  sameBehaviour: { change: string; reason: string }[];
  alsoNever: string[];
}

/** A list, not a score: a mistake here removes the check itself or cannot be taken back. A policy can add to it, never take away. */
export const NEVER: Record<Exclude<Category, "added by you">, string[]> = {
  rights: ["agent-rights/**", "**/CODEOWNERS", "tools/agent-merge-rights/**"],
  CI: [
    ".gitlab-ci.yml", "**/*.gitlab-ci.yml", ".gitlab/**", "ci/**", ".github/**", "**/package.json", "**/package-lock.json", "**/pnpm-lock.yaml", "**/yarn.lock",
    "**/vitest.config.*", "**/vitest.workspace.*", "**/vite.config.*", "**/jest.config.*", "**/stryker.*", "**/tsconfig*.json", "**/.npmrc",
  ],
  infrastructure: ["charts/**", "helm/**", "infra/**", "infrastructure/**", "terraform/**", "**/*.tf", "**/*.tfvars", "k8s/**", "deploy/**", "**/Dockerfile*", "**/docker-compose*"],
  secrets: ["**/.env*", "**/*secret*", "**/*secret*/**", "**/*credential*", "**/*credential*/**", "**/*.pem", "**/*.key"],
  payments: ["**/*payment*", "**/*payment*/**", "**/*billing*", "**/*billing*/**", "**/*checkout*", "**/*checkout*/**"],
};

export function matches(pattern: string, path: string): boolean {
  const source = pattern
    .replace(/[.+^${}()|[\]\\?]/g, "\\$&")
    .replace(/^\*\*\/|\/\*\*\/|\/\*\*$|\*/g, (part) => (part === "**/" ? "(?:.*/)?" : part === "/**/" ? "/(?:.*/)?" : part === "/**" ? "/.*" : "[^/]*"));
  return new RegExp(`^${source}$`, "i").test(path);
}

export function protectedBy(path: string, policy: Pick<Policy, "alsoNever">): Category | null {
  for (const [category, patterns] of Object.entries(NEVER)) if (patterns.some((pattern) => matches(pattern, path))) return category as Category;
  return policy.alsoNever.some((pattern) => matches(pattern, path)) ? "added by you" : null;
}

export function defaultPolicy(): Policy {
  return {
    version: 1, measured: "never", rule: { limit: 0.8, minTried: 30 }, agents: ["*agent*", "*bot*"], partFolders: ["src", "packages", "apps", "services", "libs"],
    parts: {}, sameBehaviour: [], alsoNever: [],
  };
}

export const noPart = (policy: Pick<Policy, "partFolders">): string => `No part was found. Parts are the folders below ${policy.partFolders.join(", ")}.`;

export function partOf(path: string, policy: Pick<Policy, "partFolders">): { name: string; path: string } | null {
  for (const folder of policy.partFolders) {
    if (!path.startsWith(`${folder}/`)) continue;
    const [first, ...more] = path.slice(folder.length + 1).split("/");
    if (more.length === 0) return { name: folder, path: `${folder}/*` };
    return { name: folder === "src" ? first! : `${folder}/${first}`, path: `${folder}/${first}/` };
  }
  return null;
}

/** Nobody known to be a person counts as an agent, so that a missing name does not open the gate. */
export function isAgent(author: string | undefined, policy: Pick<Policy, "agents">): boolean {
  return !author || policy.agents.some((pattern) => matches(pattern, author));
}

export function buildPolicy(policy: Policy, parts: PartReport[], measured: string): Policy {
  return {
    ...policy, measured,
    parts: Object.fromEntries(parts.map((part) => [part.name, { path: part.path, right: part.right, why: part.why, caught: part.caught, tried: part.tried }])),
  };
}

export function readPolicy(text: string): Policy {
  const given = JSON.parse(text) as Partial<Policy>;
  const policy = { ...defaultPolicy(), ...given };
  if (given.version !== 1) throw new Error("rights.json: version 1 is expected");
  checkRule(policy.rule);
  for (const mark of policy.sameBehaviour) if (!mark.reason?.trim()) throw new Error(`rights.json: "${mark.change}" is marked as same behaviour without a reason`);
  return policy;
}

export function checkRule(rule: Rule): void {
  if (!(rule.limit > 0 && rule.limit < 1)) throw new Error("The limit is a number between 0 and 1");
  if (!(Number.isInteger(rule.minTried) && rule.minTried >= 1)) throw new Error("The smallest number of tried changes is a whole number from 1");
}
