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

--- job p43-a
agency served: Wellness Benefits Administration
role: ETL developer
months: 2023-03 to present
text: I support the benefits data warehouse. I write load jobs that the warehouse lead assigns to me.

--- job p44-b
agency served: Tax Processing Center
role: Systems analyst
months: 2006-04 to 2008-03
text: I documented interfaces between the older systems at the Tax Processing Center. I reviewed change requests for side effects. I kept the system diagrams current.

--- job p44-c
agency served: Student Aid Office
role: Software developer
months: 2008-04 to 2010-06
text: I wrote the interface documentation. I wrote service code in Java and Python for an internal case tool at the Student Aid Office. I added unit tests where there were none. I took part in code review every day. I fixed defects that users reported.

--- job p44-a
agency served: Rural Care Service
role: Identity lead
months: 2022-01 to 2025-04
text: I led identity and access management for clinic staff, about 30,000 users. I designed single sign-on and the role model and managed the rollout.

--- job p45-b
agency served: Student Aid Office
role: Systems analyst
months: 2006-07 to 2008-05
text: I documented interfaces between the older systems at the Student Aid Office. I kept the system diagrams current. I supported testers during releases.

--- job p45-c
agency served: Rail Safety Agency
role: Systems analyst
months: 2008-06 to 2010-07
text: I documented interfaces between the older systems at the Rail Safety Agency. I traced where each data field came from. I kept the system diagrams current.

--- job p45-d
agency served: Fleet Readiness Office
role: Systems analyst
months: 2010-09 to 2012-05
text: I supported testers during releases. I kept the system diagrams current. I traced where each data field came from. I reviewed change requests for side effects. I documented interfaces between the older systems at the Fleet Readiness Office.

--- job p45-a
agency served: Fleet Readiness Office
role: Identity program manager
months: 2023-03 to present
text: I lead the identity and access management program serving 120,000 users. I own the credential lifecycle, the access reviews and the team that runs them.

--- job p46-b
agency served: Institute for Disease Surveillance
role: Software developer
months: 2006-12 to 2009-02
text: I wrote service code in Java and Python for an internal case tool at the Institute for Disease Surveillance. I took part in code review every day. I added unit tests where there were none.

--- job p46-c
agency served: Water Survey
role: Database administrator
months: 2009-05 to 2011-09
text: I applied vendor patches after testing them. I wrote the monthly capacity note. I looked after the production databases of the Water Survey. I tuned slow queries and planned maintenance windows.

--- job p46-a
agency served: Student Aid Office
role: Identity engineer
months: 2019-01 to 2021-05
text: I did the integration work for single sign-on in the student portal. I built the connectors and tested logins.

--- job p47-b
agency served: Joint Logistics Command
role: Contract specialist
months: 2006-01 to 2008-05
text: I administered task orders supporting the Joint Logistics Command. I answered vendor questions about reporting dates. I kept the file ready for audit.

--- job p47-c
agency served: Student Aid Office
role: Systems analyst
months: 2008-06 to 2010-01
text: I documented interfaces between the older systems at the Student Aid Office. I kept the system diagrams current. I reviewed change requests for side effects. I traced where each data field came from. I supported testers during releases.

--- job p47-d
agency served: Rail Safety Agency
role: Database administrator
months: 2010-04 to 2011-06
text: I looked after the production databases of the Rail Safety Agency. I tuned slow queries and planned maintenance windows. I worked with developers on schema changes.

--- job p47-a
agency served: Institute for Disease Surveillance
role: DevOps lead
months: 2024-01 to present
text: I lead the build and release pipeline for the reporting applications. I designed the pipeline, added the security scans and coach the development teams on it.

--- job p48-b
agency served: Joint Logistics Command
role: Contract specialist
months: 2006-05 to 2007-07
text: I drafted modifications for the contracting officer. I administered task orders supporting the Joint Logistics Command. I tracked deliverables and invoices.

--- job p48-c
agency served: Water Survey
role: Database administrator
months: 2007-09 to 2010-01
text: I looked after the production databases of the Water Survey. I wrote the monthly capacity note. I worked with developers on schema changes.

--- job p48-a
agency served: Customs Duty Office
role: Build engineer
months: 2018-06 to 2020-09
text: I maintained parts of the continuous delivery pipeline. I wrote build scripts under the platform lead.

--- job p49-b
agency served: Fleet Readiness Office
role: Contract specialist
months: 2006-01 to 2008-04
text: I tracked deliverables and invoices. I kept the file ready for audit. I administered task orders supporting the Fleet Readiness Office. I drafted modifications for the contracting officer. I answered vendor questions about reporting dates.

--- job p49-c
agency served: Fleet Readiness Office
role: Software developer
months: 2008-07 to 2009-10
text: I took part in code review every day. I fixed defects that users reported. I wrote service code in Java and Python for an internal case tool at the Fleet Readiness Office. I wrote the interface documentation.

--- job p49-d
agency served: Water Survey
role: Software developer
months: 2009-12 to 2011-03
text: I wrote service code in Java and Python for an internal case tool at the Water Survey. I took part in code review every day. I fixed defects that users reported.

--- job p49-a
agency served: Rail Safety Agency
role: Cloud operations manager
months: 2021-07 to 2026-03
text: I led cloud operations for the inspection platform. I ran the on-call rota, the cost reviews and the patching calendar for the whole environment.

--- job p50-b
agency served: Water Survey
role: Software developer
months: 2006-04 to 2008-03
text: I added unit tests where there were none. I wrote the interface documentation. I fixed defects that users reported. I wrote service code in Java and Python for an internal case tool at the Water Survey.

--- job p50-c
agency served: Customs Duty Office
role: Business analyst
months: 2008-04 to 2009-06
text: I collected requirements from caseworkers and managers at the Customs Duty Office. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed.

--- job p50-a
agency served: Water Survey
role: Cloud operator
months: 2019-08 to 2022-10
text: I did day to day cloud operations: patching, alerts and access requests. An operations manager set the priorities.

--- job p51-b
agency served: Wellness Benefits Administration
role: Business analyst
months: 2006-09 to 2008-08
text: I collected requirements from caseworkers and managers at the Wellness Benefits Administration. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed. I kept the backlog in order. I mapped how a claim or request moved between teams.

--- job p51-c
agency served: Rail Safety Agency
role: Project manager
months: 2008-09 to 2009-12
text: I hired two people and onboarded them. I closed the project with a lessons note. I negotiated scope when the money changed. I planned releases and reported status to the client. I managed a small delivery team working for the Rail Safety Agency.

--- job p51-d
agency served: Rail Safety Agency
role: Systems analyst
months: 2010-03 to 2012-03
text: I kept the system diagrams current. I documented interfaces between the older systems at the Rail Safety Agency. I supported testers during releases.

--- job p51-a
agency served: Wellness Benefits Administration
role: Training manager
months: 2022-03 to 2024-07
text: I led user training for the new benefits screens, reaching 5,000 caseworkers. I built the course plan and managed the trainers.

--- job p52-b
agency served: Water Survey
role: Business analyst
months: 2006-03 to 2007-08
text: I collected requirements from caseworkers and managers at the Water Survey. I kept the backlog in order. I mapped how a claim or request moved between teams. I ran workshops when two groups disagreed.
