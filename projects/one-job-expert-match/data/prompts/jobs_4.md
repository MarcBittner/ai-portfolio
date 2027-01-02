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

--- job p26-a
agency served: Tax Processing Center
role: Call center manager
months: 2012-01 to 2016-12
text: I led the technical help desk for e-filing, serving at least 50,000 users. I was the manager of record for five full years.

--- job p27-b
agency served: Student Aid Office
role: Contract specialist
months: 2006-07 to 2008-03
text: I kept the file ready for audit. I answered vendor questions about reporting dates. I administered task orders supporting the Student Aid Office. I drafted modifications for the contracting officer. I tracked deliverables and invoices.

--- job p27-c
agency served: Rail Safety Agency
role: Database administrator
months: 2008-04 to 2009-06
text: I looked after the production databases of the Rail Safety Agency. I tuned slow queries and planned maintenance windows. I wrote the monthly capacity note. I applied vendor patches after testing them. I worked with developers on schema changes.

--- job p27-d
agency served: Wellness Benefits Administration
role: Program analyst
months: 2009-07 to 2011-01
text: I worked closely with the budget staff. I prepared briefing material for the program review each month. I learned how that office makes decisions. I kept the schedule and the risk log for the Wellness Benefits Administration.

--- job p27-a
agency served: Wellness Benefits Administration
role: Data conversion lead
months: 2020-02 to 2022-09
text: I led the conversion of benefits records from the old hierarchical database into the new platform. I designed the reconciliation so that every record count matched, and I signed the final report. The conversion was completed in September 2022.

--- job p28-b
agency served: Joint Logistics Command
role: Database administrator
months: 2006-02 to 2007-06
text: I looked after the production databases of the Joint Logistics Command. I applied vendor patches after testing them. I tuned slow queries and planned maintenance windows. I worked with developers on schema changes. I wrote the monthly capacity note.

--- job p28-c
agency served: Water Survey
role: Systems analyst
months: 2007-08 to 2009-07
text: I kept the system diagrams current. I traced where each data field came from. I documented interfaces between the older systems at the Water Survey. I reviewed change requests for side effects. I supported testers during releases.

--- job p28-a
agency served: Student Aid Office
role: Data lead
months: 2023-01 to 2025-02
text: I led the conversion of loan records from a legacy database. I wrote the mapping rules and ran the mock conversions. All records were converted by February 2025.

--- job p29-b
agency served: Water Survey
role: Database administrator
months: 2006-04 to 2008-01
text: I tuned slow queries and planned maintenance windows. I worked with developers on schema changes. I applied vendor patches after testing them. I wrote the monthly capacity note. I looked after the production databases of the Water Survey.

--- job p29-c
agency served: Tax Processing Center
role: Program analyst
months: 2008-04 to 2009-12
text: I learned how that office makes decisions. I kept the schedule and the risk log for the Tax Processing Center. I followed up on actions until they closed. I worked closely with the budget staff.

--- job p29-d
agency served: Institute for Disease Surveillance
role: Systems analyst
months: 2010-02 to 2012-04
text: I supported testers during releases. I reviewed change requests for side effects. I documented interfaces between the older systems at the Institute for Disease Surveillance. I traced where each data field came from. I kept the system diagrams current.

--- job p29-a
agency served: Rural Care Service
role: Capture manager
months: 2021-04 to 2023-06
text: I wrote the bid to convert the clinic benefits records from the legacy database. I led the proposal team and priced the work. We lost, so the conversion was done by someone else.

--- job p30-b
agency served: Joint Logistics Command
role: Contract specialist
months: 2006-06 to 2008-07
text: I tracked deliverables and invoices. I administered task orders supporting the Joint Logistics Command. I answered vendor questions about reporting dates. I kept the file ready for audit.

--- job p30-c
agency served: Tax Processing Center
role: Project manager
months: 2008-10 to 2011-01
text: I negotiated scope when the money changed. I managed a small delivery team working for the Tax Processing Center. I closed the project with a lessons note.

--- job p30-a
agency served: Office of Claims Processing
role: Conversion manager
months: 2019-01 to 2020-12
text: I led the conversion of claimant benefit files out of a legacy database for the claims processing office. I ran three trial loads and resolved every mismatch. The conversion finished in December 2020.

--- job p31-b
agency served: Institute for Disease Surveillance
role: Program analyst
months: 2006-07 to 2008-06
text: I kept the schedule and the risk log for the Institute for Disease Surveillance. I prepared briefing material for the program review each month. I worked closely with the budget staff. I learned how that office makes decisions.

--- job p31-c
agency served: Fleet Readiness Office
role: Systems analyst
months: 2008-07 to 2009-09
text: I supported testers during releases. I kept the system diagrams current. I traced where each data field came from. I documented interfaces between the older systems at the Fleet Readiness Office. I reviewed change requests for side effects.

--- job p31-d
agency served: Customs Duty Office
role: Systems analyst
months: 2009-10 to 2011-04
text: I kept the system diagrams current. I supported testers during releases. I documented interfaces between the older systems at the Customs Duty Office. I reviewed change requests for side effects. I traced where each data field came from.

--- job p31-a
agency served: Benefits Data Office
role: Data analyst
months: 2024-02 to 2026-06
text: I supported the conversion of benefits records. The data lead made the decisions. I profiled source tables and logged defects for them.

--- job p32-b
agency served: Water Survey
role: Software developer
months: 2006-07 to 2008-05
text: I fixed defects that users reported. I wrote service code in Java and Python for an internal case tool at the Water Survey. I wrote the interface documentation.

--- job p32-c
agency served: Institute for Disease Surveillance
role: Database administrator
months: 2008-06 to 2010-04
text: I looked after the production databases of the Institute for Disease Surveillance. I applied vendor patches after testing them. I worked with developers on schema changes.

--- job p32-a
agency served: Institute for Disease Surveillance
role: Accessibility tester
months: 2022-08 to 2026-09
text: I tested our public data pages with screen readers and keyboard only. I did the testing myself, logged each barrier and retested the fixes before release.

--- job p33-b
agency served: Rail Safety Agency
role: Contract specialist
months: 2006-02 to 2007-04
text: I answered vendor questions about reporting dates. I administered task orders supporting the Rail Safety Agency. I drafted modifications for the contracting officer. I kept the file ready for audit.

--- job p33-c
agency served: Joint Logistics Command
role: Systems analyst
months: 2007-06 to 2009-07
text: I kept the system diagrams current. I reviewed change requests for side effects. I documented interfaces between the older systems at the Joint Logistics Command. I supported testers during releases. I traced where each data field came from.

--- job p33-d
agency served: Joint Logistics Command
role: Systems analyst
months: 2009-08 to 2011-07
text: I traced where each data field came from. I documented interfaces between the older systems at the Joint Logistics Command. I reviewed change requests for side effects.

--- job p33-a
agency served: Student Aid Office
role: Accessibility lead
months: 2020-01 to 2023-08
text: I led accessibility testing of the public application forms. I set the test plan, led two testers and decided whether a release could ship.

--- job p34-b
agency served: Joint Logistics Command
role: Software developer
months: 2006-01 to 2007-12
text: I took part in code review every day. I fixed defects that users reported. I added unit tests where there were none. I wrote service code in Java and Python for an internal case tool at the Joint Logistics Command.

--- job p34-c
agency served: Institute for Disease Surveillance
role: Systems analyst
months: 2008-03 to 2009-08
text: I supported testers during releases. I reviewed change requests for side effects. I kept the system diagrams current. I traced where each data field came from. I documented interfaces between the older systems at the Institute for Disease Surveillance.

--- job p34-a
agency served: Water Survey
role: Test engineer
months: 2024-03 to present
text: I do functional and load testing of the water data website. I write automated tests for the search pages. I have not done accessibility work.

--- job p35-b
agency served: Student Aid Office
role: Project manager
months: 2006-09 to 2008-03
text: I managed a small delivery team working for the Student Aid Office. I closed the project with a lessons note. I planned releases and reported status to the client.
