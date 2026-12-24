/** names is null when the importing code takes everything or the names could not be read. */
export type Import = { to: string; names: string[] | null };
export type SourceFile = {
  path: string; lines: number; imports: Import[]; exports: string[];
  /** Name offered by this file on behalf of another one, with the file that defines it. */
  reexports: Record<string, string>;
};
export type Package = {
  name: string; dir: string; entry: string | null; publicFiles: string[]; owner: string; tested: boolean; minutes: number;
};
export type Change = { id: string; title: string; files: string[] };
export type Repo = { packages: Package[]; files: SourceFile[]; owners: Record<string, string> };
export type Policy = { contextLines: number; verifyMinutes: number; protectedPaths: string[] };
export type Fix =
  | { kind: "close"; id: string; consumer: string; provider: string; imports: number; days: number }
  | { kind: "split"; id: string; provider: string; imports: number; days: number }
  | { kind: "move"; id: string; file: string; from: string; to: string; imports: number; days: number }
  | { kind: "tests"; id: string; provider: string; imports: number; days: number };
export type Reason = { kind: "protected" | "outside" | "owners" | "context" | "verify" | "tests"; text: string };
export type Verdict = {
  change: Change; reasons: Reason[]; lines: number; minutes: number; owners: string[]; context: string[]; affected: string[]; touched: string[];
};
