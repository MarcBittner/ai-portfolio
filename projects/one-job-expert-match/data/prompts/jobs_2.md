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

--- job p09-d
agency served: Rail Safety Agency
role: Database administrator
months: 2010-09 to 2012-08
text: I tuned slow queries and planned maintenance windows. I worked with developers on schema changes. I applied vendor patches after testing them. I looked after the production databases of the Rail Safety Agency.

--- job p09-a
agency served: Department of Public Wellness
role: Information system security officer
months: 2022-02 to 2025-03
text: I led the security approval for the department's grant payment system, which was categorized moderate impact. I owned the package from the first control to the final briefing. The authorizing official signed the ATO in March 2025. The department has renewed it once since then.

--- job p10-b
agency served: Customs Duty Office
role: Software developer
months: 2006-11 to 2009-04
text: I took part in code review every day. I added unit tests where there were none. I wrote service code in Java and Python for an internal case tool at the Customs Duty Office. I wrote the interface documentation.

--- job p10-c
agency served: Rail Safety Agency
role: Project manager
months: 2009-05 to 2010-08
text: I managed a small delivery team working for the Rail Safety Agency. I planned releases and reported status to the client. I closed the project with a lessons note.

--- job p10-a
agency served: Rural Care Service
role: Security lead
months: 2021-01 to 2024-05
text: I led the preparation of the authorization package for a clinic records system rated high impact. We completed the security plan and testing. Approval was never given, because the program was cancelled before the authorizing official signed. I handed the binder to the program office in May 2024.

--- job p11-b
agency served: Fleet Readiness Office
role: Contract specialist
months: 2006-10 to 2008-01
text: I administered task orders supporting the Fleet Readiness Office. I kept the file ready for audit. I drafted modifications for the contracting officer.

--- job p11-c
agency served: Joint Logistics Command
role: Program analyst
months: 2008-02 to 2010-02
text: I prepared briefing material for the program review each month. I kept the schedule and the risk log for the Joint Logistics Command. I followed up on actions until they closed. I learned how that office makes decisions. I worked closely with the budget staff.

--- job p11-d
agency served: Water Survey
role: Systems analyst
months: 2010-03 to 2012-01
text: I reviewed change requests for side effects. I documented interfaces between the older systems at the Water Survey. I traced where each data field came from. I supported testers during releases.

--- job p11-a
agency served: Institute for Disease Surveillance
role: Security analyst
months: 2023-01 to 2026-04
text: I supported the high impact authorization to operate for the laboratory data platform. Our security lead ran it and spoke to the authorizing official. My part was gathering evidence and updating control statements. The ATO was granted in early 2026.

--- job p12-c
agency served: Student Aid Office
role: Software developer
months: 2006-02 to 2007-08
text: I wrote service code in Java and Python for an internal case tool at the Student Aid Office. I added unit tests where there were none. I fixed defects that users reported.

--- job p12-a
agency served: Air Operations Center
role: Planning officer
months: 2019-03 to 2022-03
text: I led the daily ATO cycle at the air operations center, which is the air tasking order. My cell turned commander priorities into the next day's sorties. It was a high tempo job where a mistake could do severe harm.

--- job p12-b
agency served: Institute for Disease Surveillance
role: Program analyst
months: 2022-04 to 2025-01
text: I tracked milestones and budgets for a health surveillance program. I prepared the monthly review slides. I worked with the security team but did no security work myself.

--- job p13-b
agency served: Rural Care Service
role: Database administrator
months: 2006-08 to 2008-08
text: I applied vendor patches after testing them. I worked with developers on schema changes. I wrote the monthly capacity note. I looked after the production databases of the Rural Care Service.

--- job p13-c
agency served: Fleet Readiness Office
role: Contract specialist
months: 2008-11 to 2010-07
text: I answered vendor questions about reporting dates. I kept the file ready for audit. I drafted modifications for the contracting officer. I administered task orders supporting the Fleet Readiness Office.

--- job p13-d
agency served: Customs Duty Office
role: Business analyst
months: 2010-08 to 2012-10
text: I kept the backlog in order. I ran workshops when two groups disagreed. I wrote user stories and acceptance checks. I mapped how a claim or request moved between teams. I collected requirements from caseworkers and managers at the Customs Duty Office.

--- job p13-a
agency served: Tax Processing Center
role: Security manager
months: 2019-03 to 2021-07
text: I led a high impact taxpayer system through to a granted authorization to operate. I ran the control assessment response and defended the plan of action. The authorizing official approved it in July 2021.

--- job p14-b
agency served: Rural Care Service
role: Systems analyst
months: 2006-04 to 2008-03
text: I kept the system diagrams current. I supported testers during releases. I traced where each data field came from. I documented interfaces between the older systems at the Rural Care Service.

--- job p14-c
agency served: Institute for Disease Surveillance
role: Contract specialist
months: 2008-05 to 2009-10
text: I administered task orders supporting the Institute for Disease Surveillance. I tracked deliverables and invoices. I kept the file ready for audit.

--- job p14-a
agency served: Fleet Readiness Office
role: Cyber lead
months: 2018-05 to 2022-02
text: I led the ATO for a maintenance scheduling system rated moderate impact. I managed the whole package and answered the assessor's findings. Approval was granted in 2021 and I stayed on for monitoring.

--- job p15-b
agency served: Rail Safety Agency
role: Project manager
months: 2006-05 to 2007-07
text: I negotiated scope when the money changed. I managed a small delivery team working for the Rail Safety Agency. I planned releases and reported status to the client. I hired two people and onboarded them.

--- job p15-c
agency served: Student Aid Office
role: Business analyst
months: 2007-10 to 2009-12
text: I mapped how a claim or request moved between teams. I wrote user stories and acceptance checks. I collected requirements from caseworkers and managers at the Student Aid Office. I ran workshops when two groups disagreed.

--- job p15-d
agency served: Student Aid Office
role: Database administrator
months: 2010-01 to 2012-05
text: I looked after the production databases of the Student Aid Office. I worked with developers on schema changes. I tuned slow queries and planned maintenance windows.

--- job p15-a
agency served: Rail Safety Agency
role: Security assessor
months: 2020-03 to 2023-02
text: I carried out security assessments of the track inspection systems. I tested the controls myself, interviewed the system owners and wrote the assessment reports. I did not own the authorization package.

--- job p16-b
agency served: Rural Care Service
role: Systems analyst
months: 2006-10 to 2008-04
text: I supported testers during releases. I traced where each data field came from. I documented interfaces between the older systems at the Rural Care Service. I kept the system diagrams current. I reviewed change requests for side effects.

--- job p16-c
agency served: Institute for Disease Surveillance
role: Software developer
months: 2008-06 to 2010-08
text: I wrote service code in Java and Python for an internal case tool at the Institute for Disease Surveillance. I took part in code review every day. I fixed defects that users reported.

--- job p16-a
agency served: Rural Care Service
role: Program manager
months: 2022-03 to 2025-08
text: My contractor ran the authorization to operate for our telehealth system, which was rated high impact. I was the client side manager and paid their invoices. The approval was granted in 2025, and it was their work and not mine.

--- job p17-b
agency served: Rail Safety Agency
role: Business analyst
months: 2006-08 to 2008-04
text: I collected requirements from caseworkers and managers at the Rail Safety Agency. I mapped how a claim or request moved between teams. I ran workshops when two groups disagreed.

--- job p17-c
agency served: Institute for Disease Surveillance
role: Program analyst
months: 2008-05 to 2010-06
text: I learned how that office makes decisions. I worked closely with the budget staff. I prepared briefing material for the program review each month. I kept the schedule and the risk log for the Institute for Disease Surveillance.

--- job p17-d
agency served: Fleet Readiness Office
role: Software developer
months: 2010-08 to 2011-12
text: I took part in code review every day. I added unit tests where there were none. I fixed defects that users reported. I wrote the interface documentation. I wrote service code in Java and Python for an internal case tool at the Fleet Readiness Office.

--- job p17-a
agency served: Wellness Benefits Administration
role: Assessment team lead
months: 2024-01 to 2026-08
text: I led independent security assessments of benefit systems. I planned the testing, led a team of four assessors and signed the reports that went to the authorizing official.
