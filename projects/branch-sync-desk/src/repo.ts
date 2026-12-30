export type Files = Record<string, string>;

export interface Change {
  pr: number;
  sha: string;
  title: string;
  branch: string;
  before: Files;
  after: Files;
}

export interface Repo {
  branches: Record<string, Files>;
  changes: Change[];
}

const lines = (...l: string[]) => l.join("\n") + "\n";

const cache0 = lines(
  "export function cacheKey(os: string, tool: string): string {",
  "  return `${os}-${tool}`;",
  "}",
);
const cache41 = lines(
  "export function cacheKey(os: string, tool: string, lockHash: string): string {",
  "  return `${os}-${tool}-${lockHash.slice(0, 12)}`;",
  "}",
);
const retry44 = lines(
  "export async function retry<T>(job: () => Promise<T>, tries = 3): Promise<T> {",
  "  for (let i = 1; ; i++) {",
  "    try {",
  "      return await job();",
  "    } catch (error) {",
  "      if (i >= tries) throw error;",
  "    }",
  "  }",
  "}",
);
const release0 = lines(
  'import { upload } from "./store";',
  "",
  "export async function release(files: string[]): Promise<void> {",
  "  for (const file of files) {",
  "    await upload(file);",
  "  }",
  "}",
);
const release47 = lines(
  'import { upload } from "./store";',
  'import { retry } from "./retry";',
  "",
  "export async function release(files: string[]): Promise<void> {",
  "  for (const file of files) {",
  "    await retry(() => upload(file));",
  "  }",
  "}",
);
const store = lines("export async function upload(file: string): Promise<void> {", "  console.log(`upload ${file}`);", "}");

const config0 = lines("// limits for artifact upload", "export const uploadTimeoutSeconds = 30;", "export const uploadParallel = 4;");
const config48 = lines(
  "// limits for artifact upload",
  "export const uploadTimeoutSeconds = Number(process.env.UPLOAD_TIMEOUT ?? 30);",
  "export const uploadParallel = 4;",
);
const config50 = lines("// limits for artifact upload", "export const uploadTimeoutSeconds = 120;", "export const uploadParallel = 4;");

const publish0 = lines("#!/usr/bin/env bash", "set -e", "", 'tar -czf "$NAME.tgz" dist', 'push "$NAME.tgz"');
const publish49 = lines(
  "#!/usr/bin/env bash",
  "set -e",
  "",
  'tar -czf "$NAME.tgz" dist',
  'cosign sign-blob --yes "$NAME.tgz" > "$NAME.sig"',
  'push "$NAME.tgz" "$NAME.sig"',
);
const publish52 = lines(
  "#!/usr/bin/env bash",
  "set -euo pipefail",
  "",
  'tar -czf "${NAME:?}.tgz" dist',
  'cosign sign-blob --yes "$NAME.tgz" > "$NAME.sig"',
  'push "$NAME.tgz" "$NAME.sig"',
);

const flow0 = lines(
  "name: release",
  "on: { push: { tags: ['v*'] } }",
  "permissions: write-all",
  "jobs:",
  "  publish:",
  "    runs-on: ubuntu-latest",
  "    steps:",
  "      - uses: actions/checkout@v4",
  "      - run: scripts/publish.sh",
);
const flow55 = lines(
  "name: release",
  "on: { push: { tags: ['v*'] } }",
  "permissions:",
  "  contents: read",
  "  id-token: write",
  "jobs:",
  "  publish:",
  "    runs-on: ubuntu-latest",
  "    steps:",
  "      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
  "      - run: scripts/publish.sh",
);

const C = "src/cache.ts", R = "src/release.ts", T = "src/retry.ts", G = "src/config.ts", P = "scripts/publish.sh", W = ".github/workflows/release.yml";
const base: Files = { [C]: cache0, [R]: release0, "src/store.ts": store, [G]: config0, [P]: publish0, [W]: flow0 };

const change = (pr: number, sha: string, branch: string, title: string, before: Files, after: Files): Change => ({ pr, sha, branch, title, before, after });

/** An invented build tool's repository. */
export const repo: Repo = {
  branches: {
    main: { ...base, [C]: cache41, [R]: release47, [T]: retry44, [G]: config48, [P]: publish52, [W]: flow55 },
    "release/2.x": { ...base, [C]: cache41, [T]: retry44 },
    "release/1.x": { ...base, [G]: config50 },
  },
  changes: [
    change(41, "9f3c1a7", "main", "Put the lockfile hash in the cache key", { [C]: cache0 }, { [C]: cache41 }),
    change(44, "b02d5e8", "main", "Add a retry helper", { [T]: "" }, { [T]: retry44 }),
    change(47, "5ac91f0", "main", "Retry a failed artifact upload", { [R]: release0 }, { [R]: release47 }),
    change(48, "e71b3c2", "main", "Make the upload timeout configurable", { [G]: config0 }, { [G]: config48 }),
    change(49, "3d8a6b4", "main", "Sign every published artifact", { [P]: publish0 }, { [P]: publish49 }),
    change(52, "c46f9d1", "main", "Fail the publish script on unset variables", { [P]: publish49 }, { [P]: publish52 }),
    change(55, "81e0a2f", "main", "Narrow the release token and pin checkout", { [W]: flow0 }, { [W]: flow55 }),
    change(50, "f2a7c58", "release/1.x", "Hotfix: raise the upload timeout to 120 s", { [G]: config0 }, { [G]: config50 }),
  ],
};
