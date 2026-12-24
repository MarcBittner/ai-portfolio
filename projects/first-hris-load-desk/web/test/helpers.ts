import { DEFAULT_POLICY } from "../src/core/policy";
import { readAll } from "../src/core/read";
import { buildRoster } from "../src/core/roster";
import type { Answer, Hold, Policy, Texts } from "../src/core/types";

export const HEAD = {
  sheet: "Name,Preferred name,Division,Role,Type,FTE,Start date,End date,Work email,Personal email,Salary",
  payroll: "Emp No,Surname,Given Names,Payslip Email,Cost Centre,Basis,Commenced,Terminated,Annual Pay,FTE",
  ledger: "Supplier No,Trading as,Contact,Email,Cost Centre,Day rate,First invoice,Last invoice,PO end",
  logins: "Login,Display name,Email,Department,Account type,Status,Last sign-in",
  divisions: "Code,Division,Also written as,Ops partner minutes",
};
export function texts(rows: Partial<Record<keyof typeof HEAD, string[]>>): Texts {
  const all = { divisions: ["1,Art,Art Dept,60", "2,Sound,Audio,60"], ...rows };
  return Object.fromEntries(Object.entries(HEAD).map(([k, h]) => [k, [h, ...(all[k as keyof typeof HEAD] ?? [])].join("\n")])) as Texts;
}
export const policy = (p: Partial<Policy> = {}): Policy => ({ ...DEFAULT_POLICY, asOf: "2026-03-09", payDate: "2026-03-19", ...p });
export function roster(rows: Parameters<typeof texts>[0], p: Partial<Policy> = {}, answers: Record<string, Answer> = {}, holds: Record<string, Hold> = {}) {
  const r = readAll(texts(rows));
  if (!r.data) throw new Error(JSON.stringify(r.errors));
  return buildRoster(r.data, policy(p), answers, holds);
}
