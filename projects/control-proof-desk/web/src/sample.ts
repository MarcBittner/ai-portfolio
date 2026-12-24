import type { Texts } from "./records";

export type Snapshot = { button: string; asOf: string; texts: Texts };
export const AUDIT_DATE = "2027-01-25";

const monday: Texts = {
  people: `person_id,name,emails,team,joined_at,left_at
P01,Ines Varga,ines.varga@northlot.example,IT,2022-03-01,
P02,Tom Adeyemi,tom.adeyemi@northlot.example,Data,2021-06-14,
P03,Ruth Calloway,ruth.calloway@northlot.example,Finance,2020-09-01,
P04,Sam Ortega,sam.ortega@northlot.example|s.ortega-contract@northlot.example,Data,2023-02-06,2026-11-13T17:00Z
P05,Lena Fisk,lena.fisk@northlot.example,Client success,2022-08-15,2026-10-30T16:00Z
P06,Omar Haddad,omar.haddad@northlot.example,Marketing,2024-01-08,2026-11-20T17:00Z
P07,Grace Lind,grace.lind@northlot.example,Growth,2023-05-02,2026-09-18T17:00Z
P08,Kenji Moore,kenji.moore@northlot.example,Engineering,2022-11-07,
P09,Ada Novak,ada.novak@northlot.example,Client success,2021-02-01,
P10,Paul Reyes,paul.reyes@northlot.example,Client success,2023-01-09,2025-06-30
P10,Paul Reyes,paul.reyes@northlot.example,Client success,2026-04-01,
P11,Mia Tran,mia.tran@northlot.example,Engineering,2024-10-21,
P12,Joel Brandt,joel.brandt@northlot.example,Finance,2026-06-01,2026-12-06
`,
  accounts: `system,account,owner_email,privileged,client_data,status,granted_at,last_used_at,disabled_at
Single sign-on,ines.admin,ines.varga@northlot.example,yes,no,active,2022-03-01,2026-12-07T07:40Z,
Single sign-on,sam.ortega,sam.ortega@northlot.example,no,no,disabled,2023-02-06,2026-11-13T15:52Z,2026-11-13T17:20Z
Single sign-on,lena.fisk,lena.fisk@northlot.example,no,no,disabled,2022-08-15,2026-10-30T14:10Z,2026-10-30T16:30Z
Single sign-on,omar.haddad,omar.haddad@northlot.example,no,no,disabled,2024-01-08,2026-11-20T16:45Z,2026-11-20T17:15Z
Single sign-on,grace.lind,grace.lind@northlot.example,no,no,disabled,2023-05-02,2026-09-18T15:00Z,2026-09-18T17:10Z
Single sign-on,paul.reyes,paul.reyes@northlot.example,no,no,active,2026-04-01,2026-12-04T16:20Z,
Single sign-on,joel.brandt,joel.brandt@northlot.example,no,no,active,2026-06-01,2026-12-04T15:05Z,
Data warehouse,tom.admin,tom.adeyemi@northlot.example,yes,yes,active,2021-06-14,2026-12-06T19:12Z,
Data warehouse,nightly-export-token,s.ortega-contract@northlot.example,yes,yes,active,2025-03-11,2026-12-02T02:10Z,
Data warehouse,mia.tran,mia.tran@northlot.example,no,yes,active,2024-10-21,2026-12-04T11:30Z,
CRM,ada.novak,ada.novak@northlot.example,no,yes,active,2021-02-01,2026-12-04T17:01Z,
CRM,lena.fisk,lena.fisk@northlot.example,no,yes,disabled,2022-08-15,2026-10-30T13:44Z,2026-10-30T16:31Z
Reporting tool,lena-local,lena.fisk@northlot.example,no,yes,active,2024-02-19,2026-10-29T09:15Z,
Team wiki,omar.haddad,omar.haddad@northlot.example,no,no,active,2024-01-08,2026-11-19T10:02Z,
Billing,ruth.admin,ruth.calloway@northlot.example,yes,yes,active,2020-09-01,2026-12-04T14:48Z,
Code host,kenji.admin,kenji.moore@northlot.example,yes,no,active,2022-11-07,2026-12-04T18:22Z,
Code host,mia.tran,mia.tran@northlot.example,no,no,active,2024-10-21,2026-12-04T18:40Z,
`,
  reviews: `reviewed_at,system,account,reviewer_email,decision
2026-09-21,Single sign-on,ines.admin,ines.varga@northlot.example,keep
2026-09-21,Data warehouse,tom.admin,ines.varga@northlot.example,keep
2026-09-21,Data warehouse,nightly-export-token,tom.adeyemi@northlot.example,keep
2026-09-22,Code host,kenji.admin,ines.varga@northlot.example,remove
`,
  tickets: `ticket,subject,about,closed_at
OFF-218,grace.lind@northlot.example,Offboarding,2026-09-18T17:12Z
OFF-226,lena.fisk@northlot.example,Offboarding,2026-10-30T16:35Z
OFF-231,sam.ortega@northlot.example,Offboarding,2026-11-13T17:25Z
OFF-234,omar.haddad@northlot.example,Offboarding,2026-11-20T17:20Z
OFF-240,joel.brandt@northlot.example,Offboarding,
`,
  agents: `agent,owner_email,approved_tools,client_data,changed_at,impact_assessed_at,status,stop_limit_minutes
call-summary,ada.novak@northlot.example,read_calls|write_summary,yes,2026-07-10,2026-07-22,on,5
lead-scorer,grace.lind@northlot.example,read_crm|write_score,yes,2026-05-04,2026-05-18,on,5
invoice-agent,ruth.calloway@northlot.example,read_invoices|create_draft,yes,2026-08-03,2026-08-12,on,5
report-writer,tom.adeyemi@northlot.example,read_warehouse|write_report,yes,2026-11-20,2026-06-30,on,5
policy-helper,ines.varga@northlot.example,read_policies,no,2026-06-15,2026-06-16,on,5
`,
  log: `at,agent,event,tool,client_data
2026-11-24T08:41Z,call-summary,action,read_calls,yes
2026-11-24T09:00Z,call-summary,stop,,no
2026-11-24T09:02Z,call-summary,action,write_summary,yes
2026-11-24T09:20Z,call-summary,start,,no
2026-11-24T09:28Z,lead-scorer,action,read_crm,yes
2026-11-24T09:30Z,lead-scorer,stop,,no
2026-11-24T09:50Z,lead-scorer,start,,no
2026-11-24T09:57Z,invoice-agent,action,read_invoices,yes
2026-11-24T10:00Z,invoice-agent,stop,,no
2026-11-24T10:02Z,invoice-agent,action,create_draft,yes
2026-11-24T10:11Z,invoice-agent,action,read_invoices,yes
2026-11-24T10:34Z,invoice-agent,action,create_draft,yes
2026-11-24T10:40Z,invoice-agent,start,,no
2026-11-24T11:00Z,report-writer,stop,,no
2026-11-24T11:15Z,report-writer,start,,no
2026-11-24T11:30Z,policy-helper,stop,,no
2026-11-24T11:40Z,policy-helper,start,,no
2026-11-26T13:05Z,policy-helper,action,read_policies,no
2026-11-30T09:12Z,call-summary,action,read_calls,yes
2026-11-30T09:14Z,call-summary,action,write_summary,yes
2026-12-01T06:00Z,lead-scorer,action,read_crm,yes
2026-12-01T06:03Z,lead-scorer,action,write_score,yes
2026-12-01T15:20Z,deck-builder,action,read_client_files,yes
2026-12-02T10:45Z,invoice-agent,action,create_draft,yes
2026-12-02T15:31Z,deck-builder,action,read_client_files,yes
2026-12-03T08:00Z,report-writer,action,read_warehouse,yes
2026-12-03T08:09Z,report-writer,action,write_report,yes
2026-12-04T16:02Z,deck-builder,action,write_slides,no
`,
  register: `control,status,evidence
C1,effective,Offboarding tickets closed
C2,effective,Q3 access review signed
C3,effective,AI inventory approved in June
C4,effective,Tool policy approved in June
C5,effective,Impact assessments on file
C6,effective,Stop test held on 24 November
`,
};

/** Replaces exact lines, and fails loudly if the earlier export no longer has them. */
function next(from: Texts, changes: Partial<Record<keyof Texts, { swap?: [string, string][]; add?: string }>>): Texts {
  const out = { ...from };
  for (const [file, c] of Object.entries(changes) as [keyof Texts, { swap?: [string, string][]; add?: string }][]) {
    for (const [a, b] of c.swap ?? []) {
      if (!out[file].includes(a)) throw new Error(`Sample ${file} has no "${a}"`);
      out[file] = out[file].replace(a, b);
    }
    out[file] += c.add ?? "";
  }
  return out;
}

const friday = next(monday, {
  accounts: { swap: [
    ["2026-12-04T15:05Z,\n", "2026-12-04T15:05Z,2026-12-07T09:30Z\n"],
    ["joel.brandt@northlot.example,no,no,active", "joel.brandt@northlot.example,no,no,disabled"],
    ["2026-12-02T02:10Z", "2026-12-10T02:10Z"],
    ["Reporting tool,lena-local,lena.fisk@northlot.example,no,yes,active,2024-02-19,2026-10-29T09:15Z,\n", ""],
    ["Team wiki,omar.haddad,omar.haddad@northlot.example,no,no,active,2024-01-08,2026-11-19T10:02Z,", "Team wiki,omar.haddad,omar.haddad@northlot.example,no,no,disabled,2024-01-08,2026-11-19T10:02Z,2026-12-08T09:05Z"],
    ["Code host,kenji.admin,kenji.moore@northlot.example,yes", "Code host,kenji.admin,kenji.moore@northlot.example,no"],
  ] },
  reviews: { add: `2026-12-09,Single sign-on,ines.admin,kenji.moore@northlot.example,keep
2026-12-09,Data warehouse,tom.admin,ines.varga@northlot.example,keep
2026-12-09,Billing,ruth.admin,ines.varga@northlot.example,keep
` },
  tickets: { swap: [["OFF-240,joel.brandt@northlot.example,Offboarding,", "OFF-240,joel.brandt@northlot.example,Offboarding,2026-12-07T09:35Z"]],
    add: `FIX-41,Data warehouse/nightly-export-token,Disable token,2026-12-08T15:10Z
FIX-42,Reporting tool/lena-local,Disable account,2026-12-08T15:12Z
FIX-43,Team wiki/omar.haddad,Disable account,2026-12-08T09:06Z
FIX-44,invoice-agent,Repair the stop,2026-12-08T17:30Z
` },
  agents: { swap: [
    ["lead-scorer,grace.lind", "lead-scorer,ada.novak"],
    ["yes,2026-08-03,2026-08-12", "yes,2026-12-08,2026-12-09"],
    ["yes,2026-11-20,2026-06-30", "yes,2026-11-20,2026-12-09"],
  ], add: "deck-builder,kenji.moore@northlot.example,read_client_files|write_slides,yes,2026-12-09,2026-12-09,on,5\n" },
  log: { add: `2026-12-10T10:00Z,invoice-agent,stop,,no
2026-12-10T10:03Z,invoice-agent,action,create_draft,yes
2026-12-10T10:20Z,invoice-agent,start,,no
2026-12-10T10:30Z,deck-builder,stop,,no
2026-12-10T10:45Z,deck-builder,start,,no
2026-12-10T14:12Z,deck-builder,action,read_client_files,yes
` },
});

const secondMonday = next(friday, {
  accounts: { swap: [["s.ortega-contract@northlot.example,yes,yes,active,2025-03-11,2026-12-10T02:10Z,", "s.ortega-contract@northlot.example,yes,yes,disabled,2025-03-11,2026-12-11T02:10Z,2026-12-11T17:05Z"]],
    add: "Reporting tool,lena-local,lena.fisk@northlot.example,no,yes,disabled,2024-02-19,2026-10-29T09:15Z,2026-12-08T15:11Z\n" },
});

export const SNAPSHOTS: Snapshot[] = [
  { button: "Reset sample data", asOf: "2026-12-07T08:00Z", texts: monday },
  { button: "Load Friday's export", asOf: "2026-12-11T16:00Z", texts: friday },
  { button: "Load next Monday's export", asOf: "2026-12-14T08:00Z", texts: secondMonday },
];
