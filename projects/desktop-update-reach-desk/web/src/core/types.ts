export type Platform = "win" | "mac";
export type Arch = "x64" | "arm64" | "ia32";

/** One row of the installed base: copies that behave the same when they check for an update. */
export interface InstalledGroup {
  platform: Platform;
  arch: Arch;
  version: string;
  /** What a person would type: 10.0.26100 on Windows, 15.3 on macOS. */
  os: string;
  /** Windows: publisher names pinned in the installed app-update.yml. macOS: the Team ID it is signed with. */
  trusts: string[];
  users: number;
  /** Share of these copies that is opened in any one week, 0 to 1. */
  weeklyOpen: number;
}

export interface ReleaseFile {
  name: string;
  bytes: Uint8Array;
}

export interface WinSignature {
  state: "none" | "intact" | "altered" | "unreadable";
  subject: Record<string, string>;
  subjectText: string;
  notBefore: Date | null;
  notAfter: Date | null;
  timestamp: Date | null;
}

export interface WinFacts {
  version: string | null;
  signature: WinSignature;
}

export interface MacFacts {
  problem: string | null;
  bundleId: string | null;
  version: string | null;
  minimumOs: string | null;
  archs: Arch[];
  teamId: string | null;
  hardened: boolean;
  stapled: boolean;
}

export interface FileFacts {
  name: string;
  size: number;
  sha512: string;
  win?: WinFacts;
  mac?: MacFacts;
  /** SHA-512 values this installer can have had before a signature was added to it. */
  beforeSigning: string[];
  blockmapBytes: number | null;
}

export interface FeedFile {
  url: string;
  sha512?: string;
  size?: number;
}

export interface Feed {
  version: string;
  files: FeedFile[];
  minimumSystemVersion: string | null;
  stagingPercentage: number | null;
}

export interface AppUpdate {
  url: string | null;
  publishers: string[];
}

export interface Build {
  platform: Platform;
  feedName: string;
  feedText: string | null;
  feed: Feed | null;
  feedProblem: string | null;
  files: FileFacts[];
  appUpdateText: string | null;
  appUpdate: AppUpdate | null;
}

export interface Release {
  win: Build | null;
  mac: Build | null;
}

export type OutcomeKind = "updates" | "emulated" | "current" | "held" | "refuses" | "locked" | "breaks";

export interface Outcome {
  kind: OutcomeKind;
  /** Copies the feed offers this version to; the rest wait outside a staged rollout. */
  offered: number;
  /** The line the updater writes to its log. Empty when it writes nothing useful. */
  log: string;
  why: string;
  file: string | null;
}
