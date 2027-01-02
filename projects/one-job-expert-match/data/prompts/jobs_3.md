Read each job below and record what the person did in that job, and only in that job.
A job may have no fact, one fact or several. Record only what the sentences say. Every quote must be
copied letter for letter from that job's text. Read abbreviations in their context.

Kinds of work (use only these names; pick the most specific one that the text supports):
- cloud_migration: moving systems to a cloud platform
  - mainframe_to_cloud_migration (a narrower kind of cloud_migration): moving mainframe applications to a cloud platform
    - cobol_rehosting (a narrower kind of mainframe_to_cloud_migration): moving COBOL programs off a mainframe to a cloud platform
- authorization_to_operate: taking a system through the formal approval to run it (ATO, security approval, authorization package)
- security_assessment: independently testing a system's security controls
- help_desk_operations: running or working on a help desk, service desk or call center
- data_conversion: converting data out of one system into another
  - benefits_data_conversion (a narrower kind of data_conversion): converting benefit records or benefit claim files
- software_testing: testing software
  - accessibility_testing (a narrower kind of software_testing): testing whether people with disabilities can use it
    - screen_reader_testing (a narrower kind of accessibility_testing)
- disaster_recovery, data_warehouse_build, identity_access_management, devops_pipeline, cloud_operations,
  user_training, records_management, network_operations, data_analytics
- proposal_writing: writing a company's bid or proposal
- solicitation_drafting: helping a government office write its own solicitation, work statement or request for proposals
- air_operations_planning, program_management, software_development, contract_management, business_analysis,
  database_administration, systems_analysis

Answer with JSON only: a list with one object for each job, in this shape:
{"job": "p01-a", "facts": [
 {"kind": "one kind of work",
  "part": "led" (was in charge of it) | "did" (did the work themselves) | "supported" (helped someone else who was in charge) | "reviewed" (only read or checked others' results),
  "outcome": "completed" | "granted" (an approval was given) | "not_granted" | "lost" (a bid that was lost) | "by_contractor" (another firm did it) | "ongoing" | "not_stated",
  "impact": null or "high" | "moderate" | "low" (only if the text states it),
  "users": null or the number of users the text states,
  "quote": "one or more whole sentences copied letter for letter from the job text that show this"}]}

--- job p18-b
agency served: Fleet Readiness Office
role: Systems analyst
months: 2006-02 to 2007-09
text: I documented interfaces between the older systems at the Fleet Readiness Office. I kept the system diagrams current. I supported testers during releases.

--- job p18-c
agency served: Customs Duty Office
role: Database administrator
months: 2007-11 to 2010-02
text: I worked with developers on schema changes. I looked after the production databases of the Customs Duty Office. I tuned slow queries and planned maintenance windows. I wrote the monthly capacity note. I applied vendor patches after testing them.

--- job p18-a
agency served: Student Aid Office
role: Security assessor
months: 2017-02 to 2019-11
text: I performed security assessments of the student aid web systems. I ran the scans, tested the access controls by hand and wrote up the findings.

--- job p19-b
agency served: Customs Duty Office
role: Systems analyst
months: 2006-10 to 2008-10
text: I documented interfaces between the older systems at the Customs Duty Office. I reviewed change requests for side effects. I supported testers during releases. I traced where each data field came from. I kept the system diagrams current.

--- job p19-c
agency served: Customs Duty Office
role: Software developer
months: 2008-12 to 2010-05
text: I fixed defects that users reported. I wrote the interface documentation. I took part in code review every day. I wrote service code in Java and Python for an internal case tool at the Customs Duty Office.

--- job p19-d
agency served: Wellness Benefits Administration
role: Business analyst
months: 2010-06 to 2012-03
text: I mapped how a claim or request moved between teams. I ran workshops when two groups disagreed. I collected requirements from caseworkers and managers at the Wellness Benefits Administration.

--- job p19-a
agency served: Institute for Disease Surveillance
role: Junior analyst
months: 2022-06 to 2025-05
text: I supported security assessments done by a senior assessor. I collected screenshots and booked interviews. I did not test controls on my own.

--- job p20-c
agency served: Institute for Disease Surveillance
role: Program analyst
months: 2006-07 to 2008-04
text: I kept the schedule and the risk log for the Institute for Disease Surveillance. I worked closely with the budget staff. I learned how that office makes decisions.

--- job p20-a
agency served: Student Aid Office
role: Service desk manager
months: 2016-01 to 2018-12
text: I managed the help desk for about 60,000 borrowers and school staff who used our portal. I set the staffing rota and owned the response targets.

--- job p20-b
agency served: Wellness Benefits Administration
role: Help desk manager
months: 2018-07 to 2021-06
text: At the same time as the end of my student aid contract I took over running the benefits help desk. It served 80,000 users. I led the supervisors and reported call figures each week.

--- job p21-c
agency served: Student Aid Office
role: Database administrator
months: 2006-05 to 2008-07
text: I looked after the production databases of the Student Aid Office. I applied vendor patches after testing them. I wrote the monthly capacity note.

--- job p21-d
agency served: Institute for Disease Surveillance
role: Contract specialist
months: 2008-08 to 2011-01
text: I administered task orders supporting the Institute for Disease Surveillance. I drafted modifications for the contracting officer. I answered vendor questions about reporting dates. I kept the file ready for audit. I tracked deliverables and invoices.

--- job p21-a
agency served: Customs Duty Office
role: Support manager
months: 2019-01 to 2021-12
text: I ran the trader help desk, which served 55,000 registered users. I led the shift leads and set escalation rules.

--- job p21-b
agency served: Tax Processing Center
role: Service desk lead
months: 2020-01 to 2022-12
text: Alongside my other client I led the help desk for tax preparers, some 70,000 users. I was accountable for its targets and its staff.

--- job p22-b
agency served: Water Survey
role: Database administrator
months: 2006-02 to 2007-11
text: I looked after the production databases of the Water Survey. I applied vendor patches after testing them. I tuned slow queries and planned maintenance windows.

--- job p22-c
agency served: Institute for Disease Surveillance
role: Program analyst
months: 2008-01 to 2009-05
text: I prepared briefing material for the program review each month. I kept the schedule and the risk log for the Institute for Disease Surveillance. I learned how that office makes decisions. I followed up on actions until they closed.

--- job p22-a
agency served: Fleet Readiness Office
role: Help desk manager
months: 2015-01 to 2021-12
text: I managed the help desk for the readiness reporting system. It served about 40,000 users. I ran it for seven years and rebuilt the ticket categories twice.

--- job p23-b
agency served: Tax Processing Center
role: Program analyst
months: 2006-10 to 2008-02
text: I kept the schedule and the risk log for the Tax Processing Center. I worked closely with the budget staff. I followed up on actions until they closed.

--- job p23-c
agency served: Wellness Benefits Administration
role: Software developer
months: 2008-03 to 2010-02
text: I wrote service code in Java and Python for an internal case tool at the Wellness Benefits Administration. I wrote the interface documentation. I fixed defects that users reported.

--- job p23-d
agency served: Customs Duty Office
role: Contract specialist
months: 2010-05 to 2012-07
text: I administered task orders supporting the Customs Duty Office. I answered vendor questions about reporting dates. I drafted modifications for the contracting officer.

--- job p23-a
agency served: Rail Safety Agency
role: Service manager
months: 2017-03 to 2022-02
text: I was responsible for running the service desk that supported 52,000 users across rail operators and inspectors. I led its managers and held the service levels. I handed over at the end of February 2022.

--- job p24-b
agency served: Fleet Readiness Office
role: Business analyst
months: 2006-01 to 2007-10
text: I wrote user stories and acceptance checks. I kept the backlog in order. I mapped how a claim or request moved between teams. I collected requirements from caseworkers and managers at the Fleet Readiness Office. I ran workshops when two groups disagreed.

--- job p24-c
agency served: Rural Care Service
role: Database administrator
months: 2008-01 to 2009-05
text: I applied vendor patches after testing them. I looked after the production databases of the Rural Care Service. I tuned slow queries and planned maintenance windows. I worked with developers on schema changes.

--- job p24-a
agency served: Wellness Benefits Administration
role: Senior technician
months: 2014-02 to 2024-03
text: I worked tier two on the benefits help desk, which served 200,000 users. I fixed the harder tickets and wrote knowledge articles. The desk was run by a manager from another firm; I supported it.

--- job p25-c
agency served: Water Survey
role: Database administrator
months: 2006-04 to 2008-03
text: I looked after the production databases of the Water Survey. I applied vendor patches after testing them. I wrote the monthly capacity note.

--- job p25-d
agency served: Rural Care Service
role: Project manager
months: 2008-06 to 2010-03
text: I planned releases and reported status to the client. I closed the project with a lessons note. I hired two people and onboarded them. I managed a small delivery team working for the Rural Care Service.

--- job p25-a
agency served: Institute for Disease Surveillance
role: Help desk director
months: 2018-01 to 2020-12
text: I directed the help desk for state and county reporters, 90,000 users in all. I led four team leads and owned the budget.

--- job p25-b
agency served: Rural Care Service
role: Help desk manager
months: 2022-01 to 2024-01
text: I ran the clinic help desk for 65,000 users. I was the accountable manager for staffing, targets and the night cover.

--- job p26-b
agency served: Water Survey
role: Systems analyst
months: 2006-08 to 2008-02
text: I documented interfaces between the older systems at the Water Survey. I kept the system diagrams current. I reviewed change requests for side effects.

--- job p26-c
agency served: Rural Care Service
role: Program analyst
months: 2008-04 to 2010-09
text: I prepared briefing material for the program review each month. I followed up on actions until they closed. I learned how that office makes decisions. I kept the schedule and the risk log for the Rural Care Service.
