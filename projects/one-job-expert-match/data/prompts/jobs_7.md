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

--- job p52-c
agency served: Water Survey
role: Project manager
months: 2007-10 to 2009-07
text: I managed a small delivery team working for the Water Survey. I closed the project with a lessons note. I planned releases and reported status to the client.

--- job p52-a
agency served: Student Aid Office
role: Trainer
months: 2015-04 to 2017-09
text: I delivered classroom training to school staff. I taught the modules that our training manager wrote.

--- job p53-b
agency served: Rural Care Service
role: Program analyst
months: 2006-10 to 2009-01
text: I kept the schedule and the risk log for the Rural Care Service. I followed up on actions until they closed. I learned how that office makes decisions.

--- job p53-c
agency served: Rail Safety Agency
role: Contract specialist
months: 2009-04 to 2011-04
text: I tracked deliverables and invoices. I answered vendor questions about reporting dates. I kept the file ready for audit. I administered task orders supporting the Rail Safety Agency.

--- job p53-d
agency served: Student Aid Office
role: Database administrator
months: 2011-07 to 2013-10
text: I looked after the production databases of the Student Aid Office. I tuned slow queries and planned maintenance windows. I wrote the monthly capacity note.

--- job p53-a
agency served: Tax Processing Center
role: Records manager
months: 2018-01 to 2023-12
text: I led records management for the processing center. I set retention schedules, directed the records clerks and passed two inventory reviews.

--- job p54-b
agency served: Rail Safety Agency
role: Business analyst
months: 2006-12 to 2009-05
text: I kept the backlog in order. I ran workshops when two groups disagreed. I mapped how a claim or request moved between teams. I collected requirements from caseworkers and managers at the Rail Safety Agency. I wrote user stories and acceptance checks.

--- job p54-c
agency served: Institute for Disease Surveillance
role: Project manager
months: 2009-06 to 2011-04
text: I negotiated scope when the money changed. I hired two people and onboarded them. I closed the project with a lessons note. I managed a small delivery team working for the Institute for Disease Surveillance.

--- job p54-a
agency served: Department of Public Wellness
role: Records analyst
months: 2020-02 to 2021-11
text: I did records management work at department headquarters. I indexed files, applied the retention schedules and prepared disposal lists.

--- job p55-b
agency served: Fleet Readiness Office
role: Systems analyst
months: 2006-02 to 2008-06
text: I reviewed change requests for side effects. I documented interfaces between the older systems at the Fleet Readiness Office. I supported testers during releases. I kept the system diagrams current. I traced where each data field came from.

--- job p55-c
agency served: Rail Safety Agency
role: Business analyst
months: 2008-09 to 2010-07
text: I collected requirements from caseworkers and managers at the Rail Safety Agency. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed. I mapped how a claim or request moved between teams. I kept the backlog in order.

--- job p55-d
agency served: Joint Logistics Command
role: Database administrator
months: 2010-09 to 2013-02
text: I tuned slow queries and planned maintenance windows. I looked after the production databases of the Joint Logistics Command. I applied vendor patches after testing them.

--- job p55-a
agency served: Joint Logistics Command
role: Network operations chief
months: 2017-01 to 2025-06
text: I led network operations for the command. I directed the operations floor, approved changes and ran the outage bridge.

--- job p56-b
agency served: Institute for Disease Surveillance
role: Project manager
months: 2006-09 to 2007-11
text: I planned releases and reported status to the client. I negotiated scope when the money changed. I managed a small delivery team working for the Institute for Disease Surveillance. I closed the project with a lessons note.

--- job p56-c
agency served: Institute for Disease Surveillance
role: Business analyst
months: 2008-02 to 2009-04
text: I collected requirements from caseworkers and managers at the Institute for Disease Surveillance. I ran workshops when two groups disagreed. I kept the backlog in order.

--- job p56-a
agency served: Institute for Disease Surveillance
role: Analytics lead
months: 2023-05 to present
text: I lead data analytics for outbreak reporting. I set the questions, review the models and lead five analysts.

--- job p57-b
agency served: Water Survey
role: Contract specialist
months: 2006-01 to 2008-03
text: I administered task orders supporting the Water Survey. I answered vendor questions about reporting dates. I drafted modifications for the contracting officer.

--- job p57-c
agency served: Institute for Disease Surveillance
role: Systems analyst
months: 2008-06 to 2010-09
text: I traced where each data field came from. I documented interfaces between the older systems at the Institute for Disease Surveillance. I reviewed change requests for side effects. I kept the system diagrams current.

--- job p57-d
agency served: Joint Logistics Command
role: Contract specialist
months: 2010-11 to 2012-01
text: I drafted modifications for the contracting officer. I tracked deliverables and invoices. I answered vendor questions about reporting dates. I administered task orders supporting the Joint Logistics Command. I kept the file ready for audit.

--- job p57-a
agency served: Water Survey
role: Analyst
months: 2021-02 to 2023-09
text: I did data analytics on flow records. I built dashboards and ran regressions for the hydrologists.

--- job p58-c
agency served: Rural Care Service
role: Contract specialist
months: 2006-09 to 2008-06
text: I kept the file ready for audit. I administered task orders supporting the Rural Care Service. I answered vendor questions about reporting dates. I drafted modifications for the contracting officer. I tracked deliverables and invoices.

--- job p58-a
agency served: Tax Processing Center
role: Continuity manager
months: 2019-05 to 2023-06
text: I led disaster recovery for the payment systems of the tax center. I ran the yearly failover and owned the recovery objectives.

--- job p58-b
agency served: Rail Safety Agency
role: Acquisition advisor
months: 2025-01 to 2026-05
text: I helped the Rail Safety Agency draft the work statement for its disaster recovery services. I wrote the task descriptions and the staffing requirements before the request went out.

--- job p59-a
agency served: Customs Duty Office
role: Program analyst
months: 2006-09 to 2008-02
text: I learned how that office makes decisions. I followed up on actions until they closed. I kept the schedule and the risk log for the Customs Duty Office. I worked closely with the budget staff. I prepared briefing material for the program review each month.

--- job p59-b
agency served: Institute for Disease Surveillance
role: Contract specialist
months: 2008-03 to 2010-07
text: I administered task orders supporting the Institute for Disease Surveillance. I answered vendor questions about reporting dates. I tracked deliverables and invoices. I drafted modifications for the contracting officer.

--- job p59-c
agency served: Water Survey
role: Business analyst
months: 2010-10 to 2012-03
text: I kept the backlog in order. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed. I collected requirements from caseworkers and managers at the Water Survey.

--- job p59-d
agency served: Customs Duty Office
role: Program analyst
months: 2012-05 to 2014-05
text: I kept the schedule and the risk log for the Customs Duty Office. I worked closely with the budget staff. I followed up on actions until they closed.

--- job p60-a
agency served: Student Aid Office
role: Contract specialist
months: 2006-02 to 2007-07
text: I administered task orders supporting the Student Aid Office. I drafted modifications for the contracting officer. I answered vendor questions about reporting dates. I kept the file ready for audit.

--- job p60-b
agency served: Fleet Readiness Office
role: Program analyst
months: 2007-08 to 2009-05
text: I kept the schedule and the risk log for the Fleet Readiness Office. I followed up on actions until they closed. I worked closely with the budget staff. I learned how that office makes decisions. I prepared briefing material for the program review each month.

--- job p60-c
agency served: Institute for Disease Surveillance
role: Business analyst
months: 2009-06 to 2011-05
text: I collected requirements from caseworkers and managers at the Institute for Disease Surveillance. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed.
