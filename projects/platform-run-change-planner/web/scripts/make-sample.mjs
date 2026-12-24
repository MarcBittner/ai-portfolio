// Writes src/sample.ts: invented people, work and one quarter of time entries. Run: node scripts/make-sample.mjs
import { writeFileSync } from "node:fs";

const people = `Person,Skill,Hours a week,Kind,Rate,Last week
Integration engineer,Integration,32,employee,98,
Integration contractor,Integration,32,contractor,155,6
Developer 1,Development,32,employee,104,
Developer 2,Development,32,employee,92,
Developer 3,Development,32,employee,88,
Agency developer,Development,32,contractor,140,
Platform admin 1,Configuration,32,employee,78,
Platform admin 2,Configuration,32,employee,74,
Platform admin 3,Configuration,32,employee,70,
Release manager,Test and release,32,employee,90,
Test analyst,Test and release,32,employee,72,
`;
const work = `Code,Name,State,Live week,Must land,Due week,Value a week,Shortest weeks,After,Needs
P-17,Mobile clock-in for caregivers,shipped,2,,,,,,
P-18,Referral partner portal,shipped,7,,,,,,
P-21,Visit verification file in the new state format,open,,yes,7,0,5,,Integration 200; Configuration 20; Test and release 60
P-22,Access clean-up from the audit finding,open,,yes,10,0,4,,Configuration 160; Development 80; Test and release 40
P-23,Open shift offers by text message,open,,no,7,14000,4,,Development 180; Integration 30; Test and release 50
P-24,Client intake on one screen,open,,no,11,9000,6,,Development 220; Configuration 150; Test and release 70
P-25,Payer eligibility check before the first visit,open,,no,10,11000,3,,Integration 90; Development 90; Test and release 40
P-26,Caregiver credential reminders,open,,no,7,5000,3,,Configuration 70; Development 40; Test and release 20
P-27,New look for the scheduler screen,open,,no,11,4000,6,,Development 320; Configuration 60; Test and release 60
P-28,Branch margin report,open,,no,13,3000,3,P-25,Development 90; Configuration 50
`;

// True run hours for each skill and week. Weeks 6 and 12 are the heavy ones: a clock-in outage and the holiday payroll.
const team = {
  Integration: { who: ["Integration engineer", "Integration contractor"], run: [30, 36, 40, 30, 42, 46, 28, 26, 30, 28, 26, 38, 29], builds: ["P-21", "P-25", "P-21"] },
  Development: { who: ["Developer 1", "Developer 2", "Developer 3", "Agency developer"], run: [44, 40, 52, 46, 50, 62, 48, 44, 54, 46, 42, 66, 50], builds: ["P-23", "P-24", "P-27"] },
  Configuration: { who: ["Platform admin 1", "Platform admin 2", "Platform admin 3"], run: [46, 42, 48, 44, 50, 56, 48, 44, 50, 46, 42, 60, 48], builds: ["P-22", "P-24", "P-26"] },
  "Test and release": { who: ["Release manager", "Test analyst"], run: [20, 16, 24, 18, 26, 30, 22, 18, 24, 20, 16, 34, 24], builds: ["P-21", "P-23"] },
};
const runTypes = ["incident", "service request", "incident", "vendor update", "security fix"];
const wrongCode = { Integration: ["P-21", "P-17"], Development: ["P-17", "P-23", "P-24"], Configuration: ["P-22", "P-24"], "Test and release": ["P-21", "P-17"] };

const rows = [];
let ticket = 4100;
let n = 0;
const add = (...r) => rows.push([r[0], r[1], r[2], `T-${++ticket}`, r[3], r[4], r[5]]);
for (let week = 1; week <= 13; week++)
  for (const [skill, t] of Object.entries(team)) {
    const share = Math.floor(t.run[week - 1] / t.who.length);
    t.who.forEach((who, i) => {
      const run = i ? share : t.run[week - 1] - share * (t.who.length - 1);
      n++;
      // About half of the run hours sit on an enhancement code, because that is the code people have open.
      const wrong = Math.round(run * (0.4 + 0.05 * (n % 4)));
      const right = run - wrong;
      const code = wrongCode[skill][n % wrongCode[skill].length];
      const old = code === "P-17" && week > 6;
      if (right) add(week, who, "RUN", runTypes[n % 5], "", right);
      if (wrong) add(week, who, code, old ? "defect" : runTypes[(n + 2) % 5], old ? "P-17" : "", wrong);
      let rest = 32 - run;
      if (skill === "Configuration" && i === 0 && week % 3 === 1) { add(week, who, "RUN", "build", "", 5); rest -= 5; }
      if (skill === "Development" && i === 1 && week >= 8 && week <= 11) { add(week, who, "P-18", "defect", "P-18", 6); rest -= 6; }
      if (rest) add(week, who, week < 3 && i === 0 && skill === "Development" ? "P-17" : t.builds[(n + week) % t.builds.length], "build", "", rest);
    });
  }
const log = "Week,Person,Charged to,Ticket,Type,About,Hours\n" + rows.map((r) => r.join(",")).join("\n") + "\n";
writeFileSync(
  new URL("../src/sample.ts", import.meta.url),
  `// Written by scripts/make-sample.mjs. Everything in it is invented.\nexport const SAMPLE = {\n  people: \`${people}\`,\n  work: \`${work}\`,\n  log: \`${log}\`,\n};\n`,
);
