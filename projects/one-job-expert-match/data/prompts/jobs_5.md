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

--- job p35-c
agency served: Institute for Disease Surveillance
role: Systems analyst
months: 2008-04 to 2009-08
text: I documented interfaces between the older systems at the Institute for Disease Surveillance. I kept the system diagrams current. I supported testers during releases. I reviewed change requests for side effects. I traced where each data field came from.

--- job p35-d
agency served: Rural Care Service
role: Business analyst
months: 2009-10 to 2011-05
text: I collected requirements from caseworkers and managers at the Rural Care Service. I wrote user stories and acceptance checks. I mapped how a claim or request moved between teams.

--- job p35-a
agency served: Customs Duty Office
role: Quality manager
months: 2021-02 to 2022-07
text: I reviewed the accessibility test reports that a vendor produced. I checked that the findings had owners. I did not test anything myself.

--- job p36-b
agency served: Rail Safety Agency
role: Database administrator
months: 2006-03 to 2008-07
text: I looked after the production databases of the Rail Safety Agency. I applied vendor patches after testing them. I worked with developers on schema changes.

--- job p36-c
agency served: Student Aid Office
role: Database administrator
months: 2008-08 to 2010-08
text: I applied vendor patches after testing them. I worked with developers on schema changes. I looked after the production databases of the Student Aid Office. I tuned slow queries and planned maintenance windows.

--- job p36-a
agency served: Tax Processing Center
role: Accessibility program lead
months: 2018-03 to 2019-10
text: I led the accessibility testing program for the public filing pages. I ran test sessions with screen reader users and owned the defect list.

--- job p37-c
agency served: Institute for Disease Surveillance
role: Systems analyst
months: 2006-05 to 2008-10
text: I documented interfaces between the older systems at the Institute for Disease Surveillance. I kept the system diagrams current. I traced where each data field came from. I reviewed change requests for side effects. I supported testers during releases.

--- job p37-d
agency served: Joint Logistics Command
role: Systems analyst
months: 2009-01 to 2011-01
text: I traced where each data field came from. I reviewed change requests for side effects. I documented interfaces between the older systems at the Joint Logistics Command. I supported testers during releases. I kept the system diagrams current.

--- job p37-a
agency served: Rural Care Service
role: Migration lead
months: 2021-09 to 2023-06
text: I led the migration of the rural claims mainframe to a government cloud. I owned the cutover and the rollback plan. The move was completed in June 2023.

--- job p37-b
agency served: Wellness Benefits Administration
role: Acquisition advisor
months: 2025-02 to 2026-06
text: I helped the Wellness Benefits Administration write the work statement for moving its benefits records off the mainframe. I drafted the task descriptions and advised on the key personnel wording. The request for proposals went out after my contract ended.

--- job p38-b
agency served: Rural Care Service
role: Program analyst
months: 2006-09 to 2008-05
text: I kept the schedule and the risk log for the Rural Care Service. I learned how that office makes decisions. I prepared briefing material for the program review each month.

--- job p38-c
agency served: Rural Care Service
role: Business analyst
months: 2008-06 to 2010-07
text: I collected requirements from caseworkers and managers at the Rural Care Service. I mapped how a claim or request moved between teams. I wrote user stories and acceptance checks. I kept the backlog in order.

--- job p38-a
agency served: Institute for Disease Surveillance
role: Continuity lead
months: 2023-02 to 2025-09
text: I led disaster recovery for the surveillance platform. I wrote the recovery plan, ran the failover exercises and fixed what they exposed.

--- job p39-b
agency served: Water Survey
role: Business analyst
months: 2006-09 to 2009-01
text: I ran workshops when two groups disagreed. I wrote user stories and acceptance checks. I mapped how a claim or request moved between teams. I collected requirements from caseworkers and managers at the Water Survey.

--- job p39-c
agency served: Rail Safety Agency
role: Software developer
months: 2009-03 to 2010-12
text: I wrote service code in Java and Python for an internal case tool at the Rail Safety Agency. I wrote the interface documentation. I fixed defects that users reported.

--- job p39-d
agency served: Institute for Disease Surveillance
role: Project manager
months: 2011-02 to 2013-06
text: I negotiated scope when the money changed. I hired two people and onboarded them. I managed a small delivery team working for the Institute for Disease Surveillance.

--- job p39-a
agency served: Joint Logistics Command
role: Recovery manager
months: 2019-04 to 2022-01
text: I led disaster recovery planning and exercises for the logistics systems. I owned the recovery site and reported exercise results to the command. My last exercise was in January 2022.

--- job p40-b
agency served: Wellness Benefits Administration
role: Business analyst
months: 2006-02 to 2008-06
text: I wrote user stories and acceptance checks. I kept the backlog in order. I ran workshops when two groups disagreed. I collected requirements from caseworkers and managers at the Wellness Benefits Administration.

--- job p40-c
agency served: Water Survey
role: Database administrator
months: 2008-08 to 2010-03
text: I tuned slow queries and planned maintenance windows. I worked with developers on schema changes. I looked after the production databases of the Water Survey.

--- job p40-a
agency served: Tax Processing Center
role: Backup engineer
months: 2021-01 to 2024-06
text: I did the disaster recovery work for the tax databases as a hands-on engineer. I configured replication and ran restores. A recovery manager led the program.

--- job p41-b
agency served: Fleet Readiness Office
role: Project manager
months: 2006-07 to 2007-12
text: I planned releases and reported status to the client. I managed a small delivery team working for the Fleet Readiness Office. I negotiated scope when the money changed.

--- job p41-c
agency served: Water Survey
role: Business analyst
months: 2008-03 to 2010-06
text: I wrote user stories and acceptance checks. I collected requirements from caseworkers and managers at the Water Survey. I ran workshops when two groups disagreed.

--- job p41-d
agency served: Tax Processing Center
role: Contract specialist
months: 2010-07 to 2012-08
text: I administered task orders supporting the Tax Processing Center. I drafted modifications for the contracting officer. I kept the file ready for audit.

--- job p41-a
agency served: Customs Duty Office
role: Warehouse lead
months: 2020-03 to 2023-05
text: I led the build of the duty data warehouse. I designed the dimensional model and led six developers until it was in daily use.

--- job p42-b
agency served: Tax Processing Center
role: Program analyst
months: 2006-02 to 2007-05
text: I learned how that office makes decisions. I followed up on actions until they closed. I kept the schedule and the risk log for the Tax Processing Center.

--- job p42-c
agency served: Rural Care Service
role: Contract specialist
months: 2007-06 to 2008-10
text: I administered task orders supporting the Rural Care Service. I answered vendor questions about reporting dates. I drafted modifications for the contracting officer.

--- job p42-a
agency served: Rail Safety Agency
role: Data architect
months: 2016-02 to 2018-08
text: I led the design and build of the incident data warehouse for rail safety. I chose the model and ran the team that loaded it.

--- job p43-b
agency served: Fleet Readiness Office
role: Database administrator
months: 2006-07 to 2008-12
text: I looked after the production databases of the Fleet Readiness Office. I tuned slow queries and planned maintenance windows. I wrote the monthly capacity note.

--- job p43-c
agency served: Fleet Readiness Office
role: Systems analyst
months: 2009-03 to 2010-09
text: I traced where each data field came from. I documented interfaces between the older systems at the Fleet Readiness Office. I reviewed change requests for side effects. I supported testers during releases.

--- job p43-d
agency served: Rural Care Service
role: Business analyst
months: 2010-10 to 2012-07
text: I wrote user stories and acceptance checks. I kept the backlog in order. I collected requirements from caseworkers and managers at the Rural Care Service.
