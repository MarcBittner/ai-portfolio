export type Status = "green" | "yellow" | "red";
export type Verdict = "on_track" | "at_risk" | "miss";

export interface Item {
  id: string;
  name: string;
  points: number;
  value: number;
  kind: "core" | "compliance" | "optional";
  needs: string[];
  platform?: boolean;
  lean?: { name: string; points: number; value: number };
  addedAfterCommit?: boolean;
}

export interface Ticket { id: string; points: number; started: string; done: string }
export interface Deploy { date: string; failed: boolean; what: string }
export interface Bug { date: string; where: "production" | "test"; title: string }
export interface Sprint { name: string; committed: number; delivered: number }

export interface Milestone {
  id: string;
  team: string;
  name: string;
  date: string;
  /** claims are quoted from said; a claim that is missing here was not made. */
  reported: { status: Status; said: string; claims: { progress?: string; date: string; platform?: string; pace?: string } };
  platform?: { service: string; promised: string; slipped: string };
  items: Item[];
  tickets: Ticket[];
  deploys: Deploy[];
  bugs: Bug[];
  sprints: Sprint[];
}

export interface Plan { changes: string[]; platformSlipped: boolean }
