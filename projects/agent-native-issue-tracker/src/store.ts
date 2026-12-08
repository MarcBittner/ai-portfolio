import { SEED_ISSUES, TEAMS } from "./data";
import { Issue, Label, Priority, TeamCode } from "./types";
import type { Run } from "./agent";

export class Tracker {
  issues = new Map<string, Issue>(SEED_ISSUES().map((i) => [i.id, i]));
  runs = new Map<string, Run>();
  audit: string[] = [];
  applied = new Set<string>();
  touched = Date.now();
  private seq: Record<TeamCode, number> = { PLAT: 104, WEB: 203, MOB: 302, AI: 403 };

  create(d: { title: string; text: string; team: TeamCode; priority: Priority; labels: Label[]; assignee: string | null }): Issue {
    this.seq[d.team]++;
    const issue: Issue = { id: `${d.team}-${this.seq[d.team]}`, ...d, status: "todo", comments: [] };
    this.issues.set(issue.id, issue);
    this.audit.push(`${issue.id} created by a person from an intake proposal`);
    return issue;
  }
  leadOf(team: TeamCode): string { return TEAMS.find((t) => t.code === team)!.lead; }
}
