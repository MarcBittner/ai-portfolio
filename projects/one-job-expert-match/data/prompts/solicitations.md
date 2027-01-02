Read the solicitations and amendments below.
For each solicitation list every requirement about what a named key person must have done.
Also list every other sentence that contains "shall", "must" or "at a minimum" and is not one of those
requirements, with a short reason why it is not about a person's experience.
For each amendment give the change, and read the revised requirement again.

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

Answer with JSON only:
{"requirements": [ one object per requirement:
{"solicitation": "s1", "office": "the issuing office as written", "number": 1,
 "section": "L.3.1", "title": "the position, 1 to 3 words",
 "plain": "what the person must have done, in plain words, at most 22 words, starting with a past participle",
 "quote": "the requirement sentence, copied letter for letter from the text",
 "kind": "one kind of work",
 "parts": ["led"] or ["led","did"],
 "impact": null or a list from "high","moderate","low",
 "sector": null or one of "health","defense","finance","transport","land","education",
 "outcome": null or "completed" or "granted",
 "within_years": null or a whole number of years before the proposal due date,
 "min_users": null or a whole number,
 "min_years": null or a whole number of years of that work in all} ],
 "other_sentences": [{"solicitation": "s1", "quote": "copied letter for letter", "reason": "..."}],
 "amendments": [{"solicitation": "s1", "amendment": 1, "old": "the words replaced, letter for letter",
   "new": "the new words, letter for letter", "requirement": the revised requirement object, its quote being the new sentence}]}

a1 is amendment 1 and a2 is amendment 2 of s1.

===== s1.txt =====
REQUEST FOR PROPOSALS WBA-27-R-0004
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Wellness Benefits Administration, Department of Public Wellness
Title: Move of the Benefits Records System from the Mainframe to a Government Cloud
Date issued: December 7, 2026
Proposals due: January 28, 2027

SECTION C. THE WORK

C.1 Background. The Wellness Benefits Administration keeps the benefit records of about nine million people. The records live in a hierarchical database on a mainframe that is more than thirty years old. Nightly batch cycles calculate entitlements, produce notices and send payment files. The people who wrote these programs have retired, and the hardware support contract ends in 2029. The agency will move the system to a government cloud without interrupting payments.

C.2 Scope. The contractor shall move the benefits records application, its batch cycles and its online screens from the mainframe to an approved government cloud. The contractor shall convert every benefits record and reconcile the counts before any cycle runs in the new environment. The contractor shall keep the old system able to run until the agency accepts three consecutive monthly payment cycles. The contractor shall support about 4,000 agency users and 61,000 partner users after the move.

C.3 Security. The system holds health and financial information. The agency has categorized it as high impact, which means that a failure would do severe harm. The new environment must receive an authorization to operate before any real record enters it. The contractor shall prepare the evidence and support the agency's authorizing official.

C.4 Help desk. The contractor shall run a help desk for agency and partner users from the first day of parallel operation. The help desk shall answer 80 percent of calls within two minutes and shall report its figures weekly.

C.5 Accessibility. All public and staff screens must work with a keyboard alone and with a screen reader. The contractor shall fix each accessibility barrier found in testing before that screen is released.

C.6 Schedule. The base period is 24 months. Parallel operation starts no later than month 18. The contractor shall deliver a transition plan within 30 days of award and shall update it each quarter.

C.7 Deliverables. The contractor shall deliver a conversion plan, a reconciliation report for each trial load, a security package, a test report for each release and a monthly status report. Each deliverable shall be accepted in writing by the contracting officer's representative.

C.8 Places and hours. Work may be performed remotely. The help desk shall be staffed on federal business days from 7 a.m. to 7 p.m. Eastern time.

C.9 Records. The contractor shall keep all project records for the period set by the agency's retention schedule and shall return them at the end of the contract.

C.10 Meetings. The contractor shall hold a weekly status meeting and a monthly program review. Minutes shall be delivered within three business days.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 General. Offerors shall submit a technical volume, a staffing volume and a price volume as separate files. The technical volume shall not exceed 40 pages. Proposals shall be submitted by 2 p.m. Eastern time on the due date. Late proposals will not be considered.

L.2 Technical volume. The offeror shall describe its approach to the move, the conversion, security approval, the help desk and accessibility. The offeror shall identify the three largest risks and how each will be watched.

L.3 Key personnel. The offeror shall name one person for each of the five key positions below and shall include a resume of no more than three pages for each. One person may hold only one key position.

L.3.1 Migration Lead. The Migration Lead must have led the move of a mainframe application to a cloud platform that was completed within the five years before the proposal due date.

L.3.2 Security Lead. The Security Lead must have personally led a system categorized as high impact through to a granted authorization to operate for a health agency.

L.3.3 Help Desk Manager. The Help Desk Manager shall have, at a minimum, five years in all of managing a help desk that served at least 50,000 users.

L.3.4 Data Conversion Lead. The Data Conversion Lead must have led the conversion of benefits records out of a legacy database and seen it completed.

L.3.5 Accessibility Specialist. The Accessibility Specialist shall have performed or led accessibility testing of web applications.

L.4 Resumes. Each resume shall state, for each position held, the employer, the agency served, the role and the months worked. The offeror shall not count the same months twice when it adds up years of experience.

L.5 Letters of commitment. The offeror shall include a signed letter of commitment for each key person who is not yet an employee. Each letter must state that the person will be available from the date of award.

L.6 Past performance. The offeror shall describe up to three contracts of similar size performed in the last six years and shall give a contact for each.

L.7 Questions. Questions must be sent to the contracting officer in writing no later than December 22, 2026. Answers will be published to all offerors.

L.8 Amendments. Offerors shall acknowledge receipt of each amendment in the cover letter of the proposal.

L.9 Price volume. The price volume shall give labor categories, hours and rates for the base period and each option period. Offerors shall state their assumptions.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 Basis of award. The agency will award to the offeror whose proposal gives the best value to the government. Technical merit, staffing and past performance, taken together, are more important than price.

M.2 Technical approach. Evaluators will judge whether the approach can move the system without missing a payment cycle, and how well the risks are understood.

M.3 Key personnel. A key person who does not meet the requirement in section L.3 makes the staffing volume unacceptable. Beyond the minimum, evaluators will give more weight to recent and relevant experience.

M.4 Past performance. Evaluators will consider how current and how relevant each described contract is.

M.5 Price. Price will be judged for reasonableness and for consistency with the staffing volume.

M.6 Discussions. The agency intends to award without discussions but may hold them. An offeror shall be prepared to present its Migration Lead for a one hour interview if the agency asks.

===== a1.txt =====
AMENDMENT 0001 to WBA-27-R-0004
Made-up amendment for a demonstration.
Effective January 4, 2027. The proposal due date is unchanged. All other terms remain unchanged. Offerors shall acknowledge receipt of this amendment.

Change 1. Section L.3.2 is revised.
REPLACE: The Security Lead must have personally led a system categorized as high impact through to a granted authorization to operate for a health agency.
WITH: The Security Lead must have personally led a system categorized as moderate or high impact through to a granted authorization to operate for a health agency.

===== a2.txt =====
AMENDMENT 0002 to WBA-27-R-0004
Made-up amendment for a demonstration.
Effective January 4, 2027. The proposal due date is unchanged. All other terms remain unchanged. Offerors shall acknowledge receipt of this amendment.

Change 1. Section L.3.1 is revised.
REPLACE: The Migration Lead must have led the move of a mainframe application to a cloud platform that was completed within the five years before the proposal due date.
WITH: The Migration Lead must have led the move of a mainframe application to a cloud platform that was completed within the three years before the proposal due date.

===== s2.txt =====
REQUEST FOR PROPOSALS RCS-27-R-0011
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Rural Care Service, Department of Public Wellness
Title: Clinic Platform Support
Proposals due: January 22, 2027

SECTION C. THE WORK

C.1 The contractor shall run the shared platform used by rural clinics. The contractor shall release changes every two weeks and shall keep patient data inside approved systems. Each release shall be recorded.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 The offeror shall name one person for each key position and include a resume for each.

L.2.1 Security Assessor. The Security Assessor must have performed or led a security assessment of a system within the three years before the proposal due date.

L.2.2 DevOps Lead. The DevOps Lead shall have led a build and release pipeline.

L.2.3 Training Lead. The Training Lead must have led user training that reached at least 3,000 users.

L.2.4 Identity Lead. The Identity Lead must have led identity and access management work for a health agency.

L.2.5 Analytics Lead. The Analytics Lead shall have led data analytics work for a health agency.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.

===== s3.txt =====
REQUEST FOR PROPOSALS TPC-27-R-0002
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Tax Processing Center, Department of Revenue Services
Title: Processing Systems Operations
Proposals due: January 29, 2027

SECTION C. THE WORK

C.1 The contractor shall operate the processing systems through two filing seasons. The contractor shall retain return data as the schedule requires and shall restore service after any outage within eight hours.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 Key personnel must be named in the proposal. The offeror shall give a resume for each of them.

L.2.1 Conversion Lead. The Conversion Lead must have led a data conversion that was completed.

L.2.2 Records Lead. The Records Lead shall have, at a minimum, five years in all of leading records management.

L.2.3 Warehouse Lead. The Warehouse Lead must have led the build of a data warehouse.

L.2.4 Recovery Lead. The Recovery Lead must have led disaster recovery for a finance agency.

L.2.5 Cloud Operations Lead. The Cloud Operations Lead shall have led cloud operations within the four years before the proposal due date.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.

===== s4.txt =====
REQUEST FOR PROPOSALS JLC-27-R-0019
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Joint Logistics Command, Department of Territorial Defense
Title: Logistics Network Sustainment
Proposals due: January 25, 2027

SECTION C. THE WORK

C.1 The contractor shall sustain the logistics network and its supporting systems. The contractor shall restore priority services first after any failure. All changes shall pass the command's change board.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 The offeror shall name one person for each key position.

L.2.1 Security Lead. The Security Lead must have led a system categorized as high impact to a granted authorization to operate for a defense agency.

L.2.2 Identity Manager. The Identity Manager must have led identity and access management serving at least 100,000 users.

L.2.3 Network Lead. The Network Lead shall have led network operations.

L.2.4 Continuity Lead. The Continuity Lead must have led disaster recovery for a defense agency.

L.2.5 Modernization Lead. The Modernization Lead must have led the move of a mainframe application to a cloud platform for a defense agency and seen it completed.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.

===== s5.txt =====
REQUEST FOR PROPOSALS IDS-27-R-0007
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Institute for Disease Surveillance, Department of Public Wellness
Title: Surveillance Platform Renewal
Proposals due: February 1, 2027

SECTION C. THE WORK

C.1 The contractor shall renew the surveillance platform and shall keep weekly reporting running during the change. Public pages shall remain usable by everyone.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 The offeror shall name one person for each key position.

L.2.1 Security Lead. The Security Lead must have led a system through to a granted authorization to operate for a health agency.

L.2.2 Migration Lead. The Migration Lead must have led the move of a mainframe application to a cloud platform for a finance agency, completed within the six years before the proposal due date.

L.2.3 Accessibility Lead. The Accessibility Lead must have led accessibility testing for a health agency.

L.2.4 Recovery Lead. The Recovery Lead shall have led disaster recovery for a health agency.

L.2.5 Analytics Lead. The Analytics Lead must have led data analytics work within the three years before the proposal due date.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.

===== s6.txt =====
REQUEST FOR PROPOSALS RSA-27-R-0005
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Rail Safety Agency, Department of Transport and Ports
Title: Inspection Services Support
Proposals due: February 10, 2027

SECTION C. THE WORK

C.1 The contractor shall support inspectors and operators who use the inspection systems. The contractor shall prove twice a year that the systems can be restored.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 The offeror shall name one person for each key position.

L.2.1 Help Desk Manager. The Help Desk Manager shall have, at a minimum, three years in all of managing a help desk that served at least 20,000 users.

L.2.2 Recovery Lead. The Recovery Lead must have led disaster recovery work that was performed within the five years before the proposal due date.

L.2.3 Cloud Operations Lead. The Cloud Operations Lead must have led cloud operations for a transport agency.

L.2.4 Data Architect. The Data Architect must have led the build of a data warehouse for a transport agency.

L.2.5 Assessor. The Assessor shall have performed or led a security assessment for a transport agency.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.

===== s7.txt =====
REQUEST FOR PROPOSALS WBA-27-R-0009
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Wellness Benefits Administration, Department of Public Wellness
Title: Benefit Office Support Services
Proposals due: February 5, 2027

SECTION C. THE WORK

C.1 The contractor shall support the benefit offices with systems, records and training. The contractor shall protect personal information at all times.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 The offeror shall name one person for each key position.

L.2.1 Conversion Lead. The Conversion Lead must have led a data conversion for a health agency that was completed.

L.2.2 Identity Lead. The Identity Lead must have led identity and access management serving at least 50,000 users.

L.2.3 Records Specialist. The Records Specialist shall have performed or led records management for a health agency.

L.2.4 Training Lead. The Training Lead must have led user training for a health agency.

L.2.5 Release Lead. The Release Lead must have led a build and release pipeline for a health agency.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.

===== s8.txt =====
REQUEST FOR PROPOSALS SAO-27-R-0003
Made-up solicitation for a demonstration. Nothing here is a real procurement.

Issued by: Student Aid Office, Department of Learning and Work
Title: Aid Systems Support
Proposals due: February 12, 2027

SECTION C. THE WORK

C.1 The contractor shall support the aid application and loan systems. The contractor shall test every public form before release.

SECTION L. INSTRUCTIONS TO OFFERORS

L.1 The offeror shall name one person for each key position.

L.2.1 Accessibility Lead. The Accessibility Lead must have led accessibility testing of web applications.

L.2.2 Conversion Lead. The Conversion Lead must have led a data conversion for an education agency that was completed.

L.2.3 Assessor. The Assessor shall have performed or led a security assessment for an education agency.

L.2.4 Help Desk Manager. The Help Desk Manager shall have, at a minimum, five years in all of managing a help desk that served at least 50,000 users.

L.2.5 Security Lead. The Security Lead must have led a system through to a granted authorization to operate for an education agency.

SECTION M. HOW PROPOSALS ARE JUDGED

M.1 The agency will judge the technical approach, the key personnel and the price. Recent experience carries more weight.
