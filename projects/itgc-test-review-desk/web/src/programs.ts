import type { Column, Row } from "./csv";
import { show, toDay, workdaysBetween } from "./dates";

export type ProgramId = "leavers" | "joiners" | "changes" | "reviews";
export interface Failure { text: string; severe?: boolean }

export interface Program {
  id: ProgramId;
  name: string;
  control: string;
  /** What one tested item is called. */
  noun: [one: string, many: string];
  /** Key and event date, the same in the sampled list and the independent record. */
  key: string;
  date: string;
  listHint: string;
  recordHint: string;
  record: string;
  evidence: Column[];
  limit?: string;
  test: (row: Row, on: string, limitDays: number) => Failure[];
}

const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();
const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export const PROGRAMS: Record<ProgramId, Program> = {
  leavers: {
    id: "leavers", name: "Leavers lose access", noun: ["leaver", "leavers"], key: "employee_id", date: "left_on",
    control: "Access is switched off within the allowed working days after a person leaves.",
    listHint: "The list of leavers the sample was picked from.",
    record: "HR leavers record", recordHint: "Leavers straight from HR. Accounts that were never switched off are missing from a list of disabled accounts.",
    evidence: [{ name: "employee_id" }, { name: "disabled_on", date: true }, { name: "last_login", date: true }],
    limit: "Working days allowed",
    test: (r, left, limit) => {
      const f: Failure[] = [];
      if (!r.disabled_on) f.push({ text: `Left ${show(left)} and the account is still active` });
      else {
        const d = workdaysBetween(left, r.disabled_on);
        if (d > limit) f.push({ text: `Switched off ${plural(d, "working day")} after leaving, limit ${limit}` });
      }
      if (r.last_login && toDay(r.last_login) > toDay(left)) f.push({ text: `Account used on ${show(r.last_login)}, after the person left`, severe: true });
      return f;
    },
  },
  joiners: {
    id: "joiners", name: "New access is approved first", noun: ["access grant", "access grants"], key: "request_id", date: "granted_on",
    control: "Access is given only after someone else approved it, and only for the approved role.",
    listHint: "The list of requests the sample was picked from.",
    record: "System grant log", recordHint: "Grants straight from the system. Access given without a request is missing from a list of requests.",
    evidence: [{ name: "request_id" }, { name: "user_id" }, { name: "role_requested" }, { name: "role_granted" }, { name: "approved_by" }, { name: "approved_on", date: true }],
    test: (r, on) => {
      const f: Failure[] = [];
      if (!r.approved_by || !r.approved_on) f.push({ text: "No approval on file" });
      else {
        if (toDay(r.approved_on) > toDay(on)) f.push({ text: `Approved ${show(r.approved_on)}, after access was given on ${show(on)}` });
        if (!r.user_id) f.push({ text: "No user on file, so self-approval cannot be ruled out" });
        else if (same(r.approved_by, r.user_id)) f.push({ text: `${r.user_id} approved their own access` });
      }
      if (!r.role_requested || !r.role_granted) f.push({ text: "Requested or granted role is not recorded" });
      else if (!same(r.role_requested, r.role_granted)) f.push({ text: `Asked for ${r.role_requested}, was given ${r.role_granted}` });
      return f;
    },
  },
  changes: {
    id: "changes", name: "Changes are tested and approved before release", noun: ["release", "releases"], key: "change_id", date: "deployed_on",
    control: "Every change is tested and approved before release, and no developer approves or releases their own work.",
    listHint: "The list of changes the sample was picked from.",
    record: "Deployment log", recordHint: "Releases straight from the deployment tool. A release without a ticket is missing from a list of tickets.",
    evidence: [{ name: "change_id" }, { name: "developer" }, { name: "tested_on", date: true }, { name: "approved_by" }, { name: "approved_on", date: true }, { name: "deployed_by" }],
    test: (r, on) => {
      const f: Failure[] = [];
      if (!r.approved_by || !r.approved_on) f.push({ text: "No approval on file" });
      else if (toDay(r.approved_on) > toDay(on)) f.push({ text: `Approved ${show(r.approved_on)}, after release on ${show(on)}` });
      if (!r.tested_on) f.push({ text: "No test on file" });
      else if (toDay(r.tested_on) > toDay(on)) f.push({ text: `Tested ${show(r.tested_on)}, after release on ${show(on)}` });
      if (!r.developer || !r.deployed_by) f.push({ text: `No ${r.developer ? "releaser" : "developer"} on file, so self-release cannot be ruled out` });
      else if (same(r.developer, r.deployed_by)) f.push({ text: `${r.developer} released their own change` });
      if (r.developer && r.approved_by && same(r.developer, r.approved_by)) f.push({ text: `${r.developer} approved their own change` });
      return f;
    },
  },
  reviews: {
    id: "reviews", name: "Quarterly access review", noun: ["review", "reviews"], key: "review_id", date: "due_on",
    control: "Every quarter all accounts are reviewed on time, removals are carried out, and nobody reviews themselves.",
    listHint: "The reviews the sample was picked from.",
    record: "Review calendar", recordHint: "Every review that was due, with its due date.",
    evidence: [{ name: "review_id" }, { name: "completed_on", date: true }, { name: "accounts_in_system", number: true }, { name: "accounts_reviewed", number: true },
      { name: "removals_requested", number: true }, { name: "removals_done", number: true }, { name: "own_account_reviewed" }],
    limit: "Days after quarter end a review is due",
    test: (r, due) => {
      const f: Failure[] = [];
      if (!r.completed_on) f.push({ text: "Review not completed" });
      else if (toDay(r.completed_on) > toDay(due)) f.push({ text: `Completed ${plural(toDay(r.completed_on) - toDay(due), "day")} after it was due` });
      if (!r.accounts_in_system || !r.accounts_reviewed) f.push({ text: "Account counts are not recorded" });
      else if (+r.accounts_reviewed < +r.accounts_in_system) f.push({ text: `${+r.accounts_in_system - +r.accounts_reviewed} of ${r.accounts_in_system} accounts not reviewed` });
      if (!r.removals_requested || !r.removals_done) f.push({ text: "Removal counts are not recorded" });
      else if (+r.removals_done < +r.removals_requested) f.push({ text: `${+r.removals_requested - +r.removals_done} of ${r.removals_requested} removals not carried out` });
      if (/^(yes|y|true)$/i.test(r.own_account_reviewed)) f.push({ text: "The reviewer approved their own account" });
      else if (!/^(no|n|false)$/i.test(r.own_account_reviewed)) f.push({ text: "Whether the reviewer covered their own account is not recorded" });
      return f;
    },
  },
};
