import type { Csvs } from "./data";

export type Case = { personId: string; expect: boolean; why: string };
export type Trigger = "every-day" | "on-join" | "on-join-undo";
export type Scenario = {
  id: string;
  tab: string;
  ask: string;
  query: string;
  cases: Case[];
  action: string;
  undo: string;
  stuck: string;
  trigger: Trigger;
};

export const SAMPLE_DATE = "2026-03-02";

export const SAMPLE_CSVS: Csvs = {
  employees: `id,name,title,department,status,work_state,start_date,end_date,manager_since,manager_id
E01,Mara Voss,Chief executive,Leadership,ACTIVE,NY,2016-02-01,,2016-02-01,
E02,Dana Whitfield,Sales director,Sales,ACTIVE,CA,2021-06-07,,2025-04-01,E01
E03,Omar Haddad,Support lead,Support,ACTIVE,CA,2020-09-14,,2024-11-18,E01
E04,Priya Nair,Engineering manager,Engineering,ACTIVE,CA,2019-03-04,,,E01
E05,Luis Ortega,Finance manager,Finance,ACTIVE,TX,2022-01-10,,2024-02-05,E01
E06,Grace Kim,Design manager,Design,ACTIVE,CA,2021-10-25,,2023-08-14,E01
E07,Tomas Berg,Warehouse manager,Operations,ACTIVE,TX,2023-05-15,,2025-09-03,E01
E08,Aisha Bello,People manager,People,LEAVE,CA,2020-02-17,,2024-06-10,E01
E09,Ken Sato,Security manager,IT,ACTIVE,CA,2022-08-01,,2025-02-17,E01
E10,Ruth Lindqvist,Partner manager,Sales,ACTIVE,NY,2023-11-06,,2024-09-30,E02
E11,Nina Castellanos,Product manager,Product,ACTIVE,CA,2026-01-12,,,E01
E12,Hugo Marchetti,Legal manager,Legal,ACTIVE,NY,2020-07-20,,2022-05-16,E01
E13,Ines Duarte,Marketing manager,Marketing,ACTIVE,CA,2022-04-11,,2025-12-01,E01
E14,Cole Ferris,Account executive,Sales,ACTIVE,CA,2023-02-06,,,E02
E15,Yuki Tanabe,Account executive,Sales,ACTIVE,CA,2024-07-15,,,E02
E16,Bram de Wit,Account executive,Sales,ACTIVE,NY,2024-10-07,,,E02
E17,Lena Fischer,Support agent,Support,ACTIVE,CA,2022-03-28,,,E03
E18,Arjun Patel,Software engineer,Engineering,ACTIVE,CA,2023-01-23,,,E04
E19,Carla Mendes,Accountant,Finance,TERMINATED,CA,2022-06-13,2025-11-14,,E05
E20,Wes Abbott,Accountant,Finance,ACTIVE,TX,2023-09-18,,,E05
E21,Mina Park,Designer,Design,ACTIVE,CA,2024-02-26,,,E06
E22,Dario Conti,Warehouse associate,Operations,ACTIVE,CA,2024-05-06,,,E07
E23,Zoe Lambert,Recruiter,People,ACTIVE,CA,2023-08-07,,,E08
E24,Nils Aker,Security analyst,IT,ACTIVE,CA,2024-04-15,,,E09
E25,Tess Romero,Partner associate,Sales,ACTIVE,,2025-08-18,,,E10
E26,Kofi Mensah,Product analyst,Product,ACTIVE,CA,2025-03-10,,,E11
E27,Sofia Brandt,Paralegal,Legal,ACTIVE,NY,2022-11-28,,,E12
E28,Eli Navarro,Content writer,Marketing,ACTIVE,CA,2024-09-09,,,E13
E29,Felix Arnaud,Account executive,Sales,TERMINATED,NY,2023-03-13,2026-01-09,,E02
E30,Salma Idrissi,Legal intern,Legal,TERMINATED,NY,2025-06-02,2026-01-30,,E12
E31,Jonas Weil,Operations manager,Operations,TERMINATED,TX,2021-04-19,,2022-10-03,E01
E32,Beth Okafor,Warehouse associate,Operations,TERMINATED,TX,2023-10-16,2026-02-16,,E31
E33,Leo Tran,Warehouse associate,Operations,TERMINATED,TX,2022-12-05,2025-12-19,,E07
E34,Ivo Petrov,Systems administrator,IT,ACTIVE,TX,2022-02-14,2025-08-01,,E09
E35,Noor Jansen,Inventory planner,Operations,ACTIVE,TX,2024-01-08,,,E31
E36,Pavel Novak,Data analyst,Product,ACTIVE,NY,2026-02-23,,,`,
  trainings: `id,employee_id,course,assigned_on,completed_on
T01,E01,Supervisor conduct,2024-04-01,2024-05-10
T02,E02,Supervisor conduct,2025-04-01,
T03,E04,Supervisor conduct,2025-01-15,
T04,E05,Supervisor conduct,2024-02-05,
T05,E06,Supervisor conduct,2023-08-14,2024-01-22
T06,E07,Supervisor conduct,2025-09-03,
T07,E08,Supervisor conduct,2024-06-10,
T08,E09,Data privacy,2025-02-17,2025-03-01
T09,E10,Supervisor conduct,2024-09-30,
T10,E11,Supervisor conduct,2026-01-12,
T11,E12,Supervisor conduct,2022-05-16,
T12,E13,Supervisor conduct,2025-12-01,
T13,E14,Data privacy,2023-02-06,2023-02-20
T14,E18,Data privacy,2023-01-23,`,
  devices: `id,employee_id,kind,serial,returned_on
D01,E02,Laptop,LT-2041,
D02,E04,Laptop,LT-1187,
D03,E14,Laptop,LT-3310,
D04,E19,Laptop,LT-2290,2025-11-20
D05,E29,Laptop,LT-3022,
D06,E29,Phone,PH-0871,
D07,E31,Laptop,LT-2105,
D08,E32,Laptop,LT-3187,
D09,E33,Laptop,LT-2954,2026-01-05
D10,E33,Phone,PH-0644,
D11,E34,Laptop,LT-2777,`,
  changes: `date,table,id,field,value
2026-03-06,devices,D05,returned_on,2026-03-06
2026-03-09,trainings,T02,completed_on,2026-03-09
2026-03-10,employees,E05,status,TERMINATED
2026-03-10,employees,E05,end_date,2026-03-10
2026-03-12,devices,D06,returned_on,2026-03-12
2026-03-16,employees,E08,status,ACTIVE
2026-03-20,employees,E25,work_state,CA`,
};

export const SCENARIOS: Scenario[] = [
  {
    id: "course",
    tab: "Overdue supervisor course",
    ask: "Anyone who manages somebody in California has 180 days to finish the supervisor course. If they run over, put their company card on hold. Lift the hold when they finish.",
    query: `SELECT name, manager_since
FROM employees
WHERE status = 'ACTIVE'
  AND reports.work_state = 'CA'
  AND manager_since < TODAY - 180
  AND trainings.course = 'Supervisor conduct'
  AND trainings.completed_on IS NULL`,
    cases: [
      { personId: "E02", expect: true, why: "Two people in California, eleven months in the job, course never finished." },
      { personId: "E03", expect: true, why: "Nobody ever enrolled Omar. That is exactly who we need to catch." },
      { personId: "E09", expect: true, why: "Did the privacy course, never the supervisor one." },
      { personId: "E05", expect: false, why: "The only Californian on that team left in November." },
      { personId: "E11", expect: false, why: "Hired as a manager in January. Still has time." },
      { personId: "E10", expect: false, why: "We do not know yet where Tess lives. Leave Ruth alone until we do." },
      { personId: "E06", expect: false, why: "Finished the course in 2024." },
      { personId: "E07", expect: false, why: "Day 180 is today. Late starts tomorrow." },
      { personId: "E08", expect: false, why: "On leave. We never touch cards of people on leave." },
      { personId: "E12", expect: false, why: "Whole team is in New York." },
    ],
    action: "Put card on hold",
    undo: "Lift card hold",
    stuck: "card still on hold",
    trigger: "every-day",
  },
  {
    id: "devices",
    tab: "Devices not returned",
    ask: "When someone has been gone for more than 14 days and still has one of our devices, open a return request with the courier. Close it when everything is back.",
    query: `SELECT name, end_date
FROM employees
WHERE status = 'TERMINATED'
  AND end_date < TODAY - 14
  AND devices.returned_on IS NULL`,
    cases: [
      { personId: "E29", expect: true, why: "Has a laptop and a phone. One request, not two." },
      { personId: "E33", expect: true, why: "Sent the laptop back, kept the phone." },
      { personId: "E30", expect: false, why: "Interns never get a device. A courier at Salma's door would be embarrassing." },
      { personId: "E19", expect: false, why: "Laptop came back within a week." },
      { personId: "E32", expect: false, why: "Left 14 days ago today. Not late yet." },
      { personId: "E34", expect: false, why: "Left last summer, came back, works here." },
    ],
    action: "Open return request",
    undo: "Close return request",
    stuck: "return request still open",
    trigger: "every-day",
  },
  {
    id: "approvals",
    tab: "Approver is gone",
    ask: "Expense reports stall when the approver is not there. Find every active employee whose manager is not working right now and send their approvals one level up until that changes.",
    query: `SELECT name, manager.name, manager.status
FROM employees
WHERE status = 'ACTIVE'
  AND manager.status != 'ACTIVE'`,
    cases: [
      { personId: "E23", expect: true, why: "Aisha is on leave, so Zoe's reports wait." },
      { personId: "E35", expect: true, why: "Jonas left. Nobody took the team over." },
      { personId: "E14", expect: false, why: "Dana is here and approves." },
      { personId: "E32", expect: false, why: "Left the company. Nothing to approve." },
      { personId: "E01", expect: false, why: "Mara has no manager. The board chair approves by hand." },
    ],
    action: "Reroute approvals",
    undo: "Route approvals back",
    stuck: "approvals still rerouted",
    trigger: "every-day",
  },
];
