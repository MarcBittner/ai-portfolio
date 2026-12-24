import type { Change, Package, Repo, SourceFile } from "./types";

/* An invented monorepo as a snapshot: "path lines | file names" with imports written as target or target{names}.
   A leading ~ is a path inside the same package. */
const PACKAGES: [string, string, string, number, boolean][] = [
  // dir, name, owner, test minutes, has tests
  ["apps/web", "web", "@workspace", 7, true],
  ["apps/portal", "portal", "@customers", 5, true],
  ["apps/api", "api", "@platform", 6, true],
  ["packages/shared", "shared", "@platform", 1, true],
  ["packages/db", "db", "@platform", 3, true],
  ["packages/auth", "auth", "@platform", 2, true],
  ["packages/ui", "ui", "@design", 3, true],
  ["packages/projects", "projects", "@workspace", 3, true],
  ["packages/forms", "forms", "@workspace", 4, true],
  ["packages/documents", "documents", "@documents", 4, true],
  ["packages/inspections", "inspections", "@field", 3, true],
  ["packages/billing", "billing", "@money", 3, true],
  ["packages/jobs", "jobs", "@platform", 2, false],
  ["packages/notify", "notify", "@customers", 1, true],
];

const FILES = `
packages/shared/src/index.ts 24 | ~dates{addDays,formatDay} ~money{cents,formatMoney} ~result{ok,fail} ~projectTypes{ProjectStatus,statusLabel} ~inspectionRules{nextVisit,visitLabels} ~feeTable{feeFor} ~documentKinds{documentKinds,kindOf}
packages/shared/src/dates.ts 140 |
packages/shared/src/money.ts 95 |
packages/shared/src/result.ts 60 |
packages/shared/src/projectTypes.ts 180 |
packages/shared/src/inspectionRules.ts 260 |
packages/shared/src/feeTable.ts 310 |
packages/shared/src/documentKinds.ts 150 |
packages/db/src/index.ts 30 | ~client{db} ~projects{projectRows} ~documents{documentRows} ~inspections{inspectionRows} ~invoices{invoiceRows}
packages/db/src/client.ts 170 |
packages/db/src/projects.ts 240 | ~client{db}
packages/db/src/documents.ts 210 | ~client{db}
packages/db/src/inspections.ts 190 | ~client{db}
packages/db/src/invoices.ts 260 | ~client{db}
packages/auth/src/index.ts 12 | ~session{session} ~access{can}
packages/auth/src/session.ts 220 | shared{ok}
packages/auth/src/access.ts 310 | ~session{session}
packages/ui/src/index.ts 18 | ~button{Button} ~table{Table} ~field{Field}
packages/ui/src/button.tsx 80 | ~theme{theme}
packages/ui/src/table.tsx 240 | ~theme{theme}
packages/ui/src/field.tsx 160 | ~theme{theme}
packages/ui/src/theme.ts 90 |
packages/ui/src/icons.tsx 120 | ~theme{theme}
packages/projects/src/index.ts 10 | ~timeline{timeline} ~status{moveTo}
packages/projects/src/timeline.ts 330 | shared{addDays,ProjectStatus} db{projectRows}
packages/projects/src/status.ts 210 | shared{ProjectStatus,statusLabel} db{projectRows}
packages/forms/src/index.ts 14 | ~fill{fill} ~validate{validate}
packages/forms/src/fill.ts 420 | ~schema{schema} ~mapping{mapping} shared{ok,fail}
packages/forms/src/validate.ts 280 | ~schema{schema} shared{ok}
packages/forms/src/schema.ts 640 | ~rules{rules}
packages/forms/src/rules.ts 720 |
packages/forms/src/mapping.ts 510 | ~schema{schema}
packages/documents/src/index.ts 12 | ~classify{classify} ~attach{attach}
packages/documents/src/classify.ts 380 | shared{documentKinds,kindOf} packages/forms/src/schema.ts{schema} db{documentRows}
packages/documents/src/attach.ts 260 | db{documentRows} shared{ok} packages/forms/src/mapping.ts{mapping}
packages/documents/src/extract.ts 340 | shared{kindOf}
packages/inspections/src/index.ts 10 | ~schedule{schedule} ~results{results}
packages/inspections/src/schedule.ts 290 | shared{nextVisit,addDays} db{inspectionRows}
packages/inspections/src/results.ts 230 | shared{visitLabels} db{inspectionRows}
packages/billing/src/index.ts 10 | ~invoice{invoice} ~fees{fees}
packages/billing/src/invoice.ts 350 | shared{cents,formatMoney} db{invoiceRows}
packages/billing/src/fees.ts 240 | shared{feeFor,cents}
packages/jobs/src/index.ts 16 | ~queue{enqueue} ~reminders{reminders}
packages/jobs/src/queue.ts 300 | db{db}
packages/jobs/src/reminders.ts 210 | ~queue{enqueue} notify{send} shared{addDays}
packages/notify/src/index.ts 8 | ~send{send} ~templates{templates}
packages/notify/src/send.ts 150 | ~templates{templates}
packages/notify/src/templates.ts 260 | shared{formatDay}
apps/api/src/main.ts 90 | apps/api/src/projects.ts{projects} apps/api/src/documents.ts{documents} apps/api/src/inspections.ts{inspections} apps/api/src/invoices.ts{invoices} auth{session}
apps/api/src/projects.ts 210 | projects{timeline,moveTo} auth{can} shared{ok}
apps/api/src/documents.ts 190 | documents{classify,attach} forms{fill,validate} jobs{enqueue} auth{can}
apps/api/src/inspections.ts 180 | inspections{schedule,results} auth{can}
apps/api/src/invoices.ts 170 | billing{invoice,fees} auth{can}
apps/web/src/main.tsx 70 | apps/web/src/ProjectPage.tsx{ProjectPage} apps/web/src/DocumentsPage.tsx{DocumentsPage} apps/web/src/InspectionsPage.tsx{InspectionsPage}
apps/web/src/ProjectPage.tsx 340 | ui{Table,Button} packages/ui/src/icons.tsx{icons} packages/ui/src/theme.ts{theme} shared{statusLabel,formatDay}
apps/web/src/DocumentsPage.tsx 380 | ui{Table,Field} packages/ui/src/icons.tsx{icons} packages/ui/src/theme.ts{theme} shared{documentKinds}
apps/web/src/InspectionsPage.tsx 310 | ui{Table} packages/ui/src/icons.tsx{icons} packages/ui/src/theme.ts{theme} shared{formatDay}
apps/portal/src/main.tsx 60 | apps/portal/src/StatusPage.tsx{StatusPage} apps/portal/src/PayPage.tsx{PayPage}
apps/portal/src/StatusPage.tsx 260 | ui{Table} packages/ui/src/icons.tsx{icons} shared{statusLabel,formatDay}
apps/portal/src/PayPage.tsx 240 | ui{Button,Field} packages/ui/src/icons.tsx{icons} shared{formatMoney}
`;

const CHANGES = `
Shorten the timeline when a stage is skipped | projects/timeline
Show the reason a project is on hold | projects/status
Add a stage for resubmission | shared/projectTypes projects/status
Rename the on hold label | shared/projectTypes
Group projects by week | web/ProjectPage
Sort the project table by due date | web/ProjectPage
Show a spinner while projects load | web/ProjectPage
Classify site photos as evidence | documents/classify
Classify scanned plans by sheet title | documents/classify
Reject empty uploads with a reason | documents/attach
Keep the original name of an upload | documents/attach
Link an upload to its form field | documents/attach documents/classify
Read the date from a stamped plan | documents/extract
Read tables from a scanned survey | documents/extract
Add a kind for energy reports | shared/documentKinds documents/classify
Add a kind for soil reports | shared/documentKinds
Move a visit when the crew is late | inspections/schedule
Skip public holidays when booking a visit | shared/inspectionRules inspections/schedule
Allow two visits on one day | shared/inspectionRules inspections/schedule
Rename the final visit | shared/inspectionRules
Add a rough-in visit for solar jobs | shared/inspectionRules inspections/results
Show the inspector's note | inspections/results
Book a repeat visit after a failed one | shared/inspectionRules inspections/schedule
List visits by address | web/InspectionsPage
Filter visits by crew | web/InspectionsPage
Update the fee for small jobs | shared/feeTable
Add the plan review fee | shared/feeTable billing/fees
Round fees to the nearest dollar | shared/feeTable billing/fees
Split an invoice by phase | billing/invoice
Fix the total on a credited invoice | billing/invoice
Retry a failed job three times | jobs/queue
Send reminders two days earlier | jobs/reminders
Log the job id with each error | jobs/queue
Do not remind closed projects | jobs/reminders
Reword the overdue message | notify/templates
Add a message for a passed visit | notify/templates
Check postal codes on the site form | forms/validate
Prefill the owner's address | forms/fill
Fill the contractor block from the profile | forms/fill
Add a column for site notes | packages/db/migrations/0042_site_notes.sql db/projects
Index documents by project | packages/db/migrations/0043_document_index.sql
Let a guest open one project | auth/access
Shorten sessions on shared devices | auth/session
Show the balance on the pay page | portal/PayPage
Explain each status to the customer | portal/StatusPage
Fix a wrong month at the year's end | shared/dates
Raise the contrast of disabled buttons | ui/theme
Align numbers in tables | ui/table
`;

const dirOf = Object.fromEntries(PACKAGES.map(([dir, name]) => [name, dir]));

export function sample(): { repo: Repo; changes: Change[] } {
  const paths = FILES.trim().split("\n").map((l) => l.split(" ")[0]);
  const find = (stem: string) => {
    const hit = paths.find((p) => p === stem || p.replace(/\.tsx?$/, "") === stem);
    if (!hit) throw new Error(`Sample names a missing file: ${stem}`);
    return hit;
  };
  const files = FILES.trim().split("\n").map((line): SourceFile => {
    const [head, rest] = line.split(" |");
    const [path, lines] = head.split(" ");
    const src = path.replace(/[^/]+$/, "");
    const imports = rest.trim().split(" ").filter(Boolean).map((t) => {
      const [, target, names] = /^([^{]+)\{(.+)\}$/.exec(t)!;
      const to = target.startsWith("~") ? find(src + target.slice(1)) : target.includes("/") ? target : `${dirOf[target]}/src/index.ts`;
      return { to, names: names.split(",") };
    });
    const entry = /\/src\/index\.ts$/.test(path);
    return { path, lines: Number(lines), imports, exports: [], reexports: entry ? Object.fromEntries(imports.flatMap((i) => i.names.map((n) => [n, i.to]))) : {} };
  });
  const packages = PACKAGES.map(([dir, name, owner, minutes, tested]): Package => ({
    dir, name, owner, minutes, tested, publicFiles: [], entry: paths.find((p) => p === `${dir}/src/index.ts` || p === `${dir}/src/main.ts` || p === `${dir}/src/main.tsx`)!,
  }));
  const changes = CHANGES.trim().split("\n").map((line, i): Change => {
    const [title, list] = line.split(" | ");
    return { id: `#${i + 401}`, title, files: list.split(" ").map((f) => (f.startsWith("packages/") ? f : find(`${dirOf[f.split("/")[0]]}/src/${f.split("/")[1]}`))) };
  });
  return { repo: { packages, files, owners: {} }, changes };
}

export const DEFAULT_POLICY = { contextLines: 1500, verifyMinutes: 20, protectedPaths: ["**/migrations/**", "**/auth/**"] };
