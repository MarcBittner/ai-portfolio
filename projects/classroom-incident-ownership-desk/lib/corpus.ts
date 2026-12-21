import type { SourceFile } from "./deadcode";

export const CORPUS: SourceFile[] = [
  {
    name: "assignments.ts",
    source: `export function dueSoon(a: { dueInDays: number }): boolean {
  return a.dueInDays <= 2;
}

export function legacyDueLabel(a: { dueInDays: number }): string {
  if (a.dueInDays < 0) {
    return "LATE";
  }
  if (a.dueInDays === 0) {
    return "TODAY";
  }
  return "in " + a.dueInDays + "d";
}

export function sortByDue<T extends { dueInDays: number }>(list: T[]): T[] {
  return [...list].sort((x, y) => x.dueInDays - y.dueInDays);
}

export const OLD_PAGE_SIZE = 25;
`,
  },
  {
    name: "sync.ts",
    source: `import { dueSoon, sortByDue } from "./assignments";

export function pendingForSync(list: { dueInDays: number; synced: boolean }[]) {
  return sortByDue(list.filter((a) => !a.synced && dueSoon(a)));
}

export async function retryWithBackoffV1(fn: () => Promise<void>): Promise<void> {
  for (let i = 0; i < 3; i++) {
    try {
      await fn();
      return;
    } catch (e) {
      await new Promise((r) => setTimeout(r, 100 * 2 ** i));
    }
  }
}

function debugDump(x: unknown) {
  console.log(JSON.stringify(x));
}
`,
  },
  {
    name: "report.ts",
    source: `import { pendingForSync } from "./sync";

export function summary(list: { dueInDays: number; synced: boolean }[]): string {
  return pendingForSync(list).length + " assignments waiting to sync";
}
`,
  },
  {
    name: "index.ts",
    source: `import { summary } from "./report";

export const render = (list: { dueInDays: number; synced: boolean }[]) => summary(list);
`,
  },
];
