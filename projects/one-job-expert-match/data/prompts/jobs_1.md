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

--- job p01-b
agency served: Fleet Readiness Office
role: Business analyst
months: 2006-11 to 2008-10
text: I collected requirements from caseworkers and managers at the Fleet Readiness Office. I kept the backlog in order. I wrote user stories and acceptance checks.

--- job p01-c
agency served: Fleet Readiness Office
role: Contract specialist
months: 2009-01 to 2011-02
text: I tracked deliverables and invoices. I answered vendor questions about reporting dates. I administered task orders supporting the Fleet Readiness Office. I kept the file ready for audit.

--- job p01-d
agency served: Student Aid Office
role: Database administrator
months: 2011-03 to 2012-07
text: I wrote the monthly capacity note. I worked with developers on schema changes. I applied vendor patches after testing them. I looked after the production databases of the Student Aid Office. I tuned slow queries and planned maintenance windows.

--- job p01-a
agency served: Institute for Disease Surveillance
role: Migration lead
months: 2021-03 to 2023-11
text: I led the team that moved the case surveillance system off an IBM mainframe and onto a government cloud. I wrote the cutover plan and I made the call on the night we switched. The mainframe was turned off that November and has stayed off. Reporting from county offices carried on without a missed day.

--- job p02-b
agency served: Student Aid Office
role: Contract specialist
months: 2006-10 to 2008-07
text: I answered vendor questions about reporting dates. I tracked deliverables and invoices. I administered task orders supporting the Student Aid Office. I kept the file ready for audit. I drafted modifications for the contracting officer.

--- job p02-c
agency served: Wellness Benefits Administration
role: Systems analyst
months: 2008-10 to 2010-02
text: I documented interfaces between the older systems at the Wellness Benefits Administration. I traced where each data field came from. I kept the system diagrams current.

--- job p02-a
agency served: Tax Processing Center
role: Technical lead
months: 2020-01 to 2022-08
text: I led the rehosting of our COBOL return processing programs from the mainframe to a cloud platform. We recompiled several thousand programs and replaced the job scheduler. I signed off each batch cycle before it moved. The last program left the mainframe in August 2022.

--- job p03-b
agency served: Student Aid Office
role: Project manager
months: 2006-06 to 2008-09
text: I managed a small delivery team working for the Student Aid Office. I negotiated scope when the money changed. I planned releases and reported status to the client.

--- job p03-c
agency served: Fleet Readiness Office
role: Software developer
months: 2008-11 to 2010-06
text: I added unit tests where there were none. I wrote service code in Java and Python for an internal case tool at the Fleet Readiness Office. I wrote the interface documentation. I took part in code review every day.

--- job p03-d
agency served: Rail Safety Agency
role: Software developer
months: 2010-07 to 2011-11
text: I added unit tests where there were none. I wrote service code in Java and Python for an internal case tool at the Rail Safety Agency. I fixed defects that users reported. I wrote the interface documentation.

--- job p03-a
agency served: Student Aid Office
role: Program lead
months: 2019-02 to 2021-12
text: I led the move of the loan servicing mainframe into a commercial cloud. I planned the waves and ran the weekly go or no-go meeting. We finished in December 2021 and the old machine was returned.

--- job p04-b
agency served: Rail Safety Agency
role: Business analyst
months: 2006-05 to 2008-04
text: I collected requirements from caseworkers and managers at the Rail Safety Agency. I kept the backlog in order. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed. I mapped how a claim or request moved between teams.

--- job p04-c
agency served: Institute for Disease Surveillance
role: Project manager
months: 2008-07 to 2009-09
text: I managed a small delivery team working for the Institute for Disease Surveillance. I hired two people and onboarded them. I closed the project with a lessons note. I planned releases and reported status to the client. I negotiated scope when the money changed.

--- job p04-a
agency served: Rail Safety Agency
role: Cloud lead
months: 2022-01 to 2025-06
text: I led the move of our inspection web servers from the agency's own data center into the cloud. These were Linux and Windows virtual machines, not mainframe workloads. I set the landing zone and ran the migration waves. All forty servers were moved by June 2025.

--- job p05-b
agency served: Rural Care Service
role: Program analyst
months: 2006-12 to 2009-01
text: I kept the schedule and the risk log for the Rural Care Service. I prepared briefing material for the program review each month. I worked closely with the budget staff. I learned how that office makes decisions. I followed up on actions until they closed.

--- job p05-c
agency served: Customs Duty Office
role: Contract specialist
months: 2009-04 to 2010-08
text: I administered task orders supporting the Customs Duty Office. I tracked deliverables and invoices. I answered vendor questions about reporting dates. I drafted modifications for the contracting officer.

--- job p05-d
agency served: Rural Care Service
role: Software developer
months: 2010-10 to 2013-02
text: I took part in code review every day. I wrote service code in Java and Python for an internal case tool at the Rural Care Service. I wrote the interface documentation. I fixed defects that users reported. I added unit tests where there were none.

--- job p05-a
agency served: Water Survey
role: Systems engineer
months: 2022-05 to 2024-09
text: I supported the migration of the water records mainframe to the cloud. The migration lead worked for another firm and made the decisions. I wrote test scripts and checked batch outputs for them. The move was completed in autumn 2024.

--- job p06-b
agency served: Customs Duty Office
role: Systems analyst
months: 2006-04 to 2008-03
text: I traced where each data field came from. I kept the system diagrams current. I reviewed change requests for side effects. I supported testers during releases. I documented interfaces between the older systems at the Customs Duty Office.

--- job p06-c
agency served: Rail Safety Agency
role: Program analyst
months: 2008-04 to 2009-08
text: I kept the schedule and the risk log for the Rail Safety Agency. I prepared briefing material for the program review each month. I worked closely with the budget staff.

--- job p06-a
agency served: Customs Duty Office
role: Delivery manager
months: 2021-05 to 2023-10
text: I was in charge of lifting the decades-old duty assessment batch system off the big iron and onto hosted virtual servers in a government cloud. I chose the order of the jobs and owned the weekend we flipped over. By October 2023 the big iron was powered down for good.

--- job p07-b
agency served: Water Survey
role: Software developer
months: 2006-04 to 2007-06
text: I took part in code review every day. I wrote service code in Java and Python for an internal case tool at the Water Survey. I added unit tests where there were none.

--- job p07-c
agency served: Rail Safety Agency
role: Project manager
months: 2007-09 to 2008-12
text: I hired two people and onboarded them. I planned releases and reported status to the client. I managed a small delivery team working for the Rail Safety Agency.

--- job p07-d
agency served: Water Survey
role: Project manager
months: 2009-03 to 2011-07
text: I hired two people and onboarded them. I planned releases and reported status to the client. I negotiated scope when the money changed. I managed a small delivery team working for the Water Survey.

--- job p07-a
agency served: Water Survey
role: Migration manager
months: 2019-06 to 2022-01
text: I led the transfer of the gauge station mainframe applications to a cloud platform. I ran the parallel period and decided when results matched well enough. We completed the move in January 2022.

--- job p08-c
agency served: Customs Duty Office
role: Contract specialist
months: 2006-12 to 2009-05
text: I administered task orders supporting the Customs Duty Office. I tracked deliverables and invoices. I drafted modifications for the contracting officer. I answered vendor questions about reporting dates.

--- job p08-b
agency served: Institute for Disease Surveillance
role: Network engineer
months: 2018-01 to 2020-06
text: I ran switches and firewalls for the disease surveillance laboratories. I did the network operations work on the night shift. I configured the monitoring tools and answered outages.

--- job p08-a
agency served: Joint Logistics Command
role: Security lead
months: 2023-04 to 2025-10
text: I personally led the authorization package for a supply system categorized as high impact. I wrote the system security plan with my team, drove the control testing and briefed the authorizing official. The authorization to operate was granted in September 2025.

--- job p09-b
agency served: Water Survey
role: Business analyst
months: 2006-10 to 2008-02
text: I collected requirements from caseworkers and managers at the Water Survey. I wrote user stories and acceptance checks. I ran workshops when two groups disagreed. I mapped how a claim or request moved between teams.

--- job p09-c
agency served: Water Survey
role: Contract specialist
months: 2008-05 to 2010-07
text: I answered vendor questions about reporting dates. I administered task orders supporting the Water Survey. I tracked deliverables and invoices. I drafted modifications for the contracting officer.
