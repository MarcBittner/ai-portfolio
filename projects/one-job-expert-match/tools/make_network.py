"""Writes data/network.json: the hand-written jobs below plus filler jobs. Everything is made up."""
import json
import random
from pathlib import Path

EMPLOYERS = ["Bluefen Systems", "Marrow Ridge Group", "Tallgrass Digital", "Quillon Federal",
             "Harbor Nine Partners", "Ospreyline", "Cedar Lantern Labs", "Northmoor Technical"]
NAMES = (
    "Dana Ruiz|Lee Okafor|Sam Whitaker|Priya Nair|Marcus Bell|Ana Costa|Joel Tran|Tom Becker|Grace Kim|"
    "Omar Haddad|Nina Park|Raj Mehta|Helen Ortiz|Victor Shaw|Mona Lindqvist|Carl Jensen|Irene Volkov|"
    "Ben Adeyemi|Kira Song|Luis Romero|Tessa Hunt|Aaron Pike|Yusuf Demir|Olga Petrova|Derek Cho|"
    "Fiona Walsh|Hank Moss|Sara Blum|Ivan Koval|Yara Haddon|Neil Baptiste|Lila Gomez|Peter Novak|"
    "Ruth Amari|Kofi Mensah|Ingrid Sol|Miles Archer|Noor Saleh|Gareth Lyons|Mei Tanaka|Andre Fontaine|"
    "Bea Kowalski|Sunil Rao|Colette Maas|Dmitri Orlov|Esme Harlow|Felix Dunne|Gita Iyer|Hugo Brandt|"
    "Imani Cole|Jonas Weil|Kaya Redfern|Lorenzo Vitale|Maren Holt|Nikhil Bose|Petra Svoboda|Quentin Ames|"
    "Rosa Delgado|Stellan Voss|Talia Brook"
).split("|")

PW = "Department of Public Wellness"
WBA, IDS, RCS = "Wellness Benefits Administration", "Institute for Disease Surveillance", "Rural Care Service"
CPO, BDO = "Office of Claims Processing", "Benefits Data Office"
JLC, FRO, AOC = "Joint Logistics Command", "Fleet Readiness Office", "Air Operations Center"
TPC, CDO = "Tax Processing Center", "Customs Duty Office"
RAIL, WATER, AID = "Rail Safety Agency", "Water Survey", "Student Aid Office"


def J(office, role, start, end, text):
    return {"office": office, "role": role, "start": start, "end": end, "text": " ".join(text.split())}


KEY = {
 1: [J(IDS, "Migration lead", "2021-03", "2023-11", """I led the team that moved the case surveillance system off an IBM mainframe and onto a government cloud.
   I wrote the cutover plan and I made the call on the night we switched. The mainframe was turned off that November and has stayed off.
   Reporting from county offices carried on without a missed day.""")],
 2: [J(TPC, "Technical lead", "2020-01", "2022-08", """I led the rehosting of our COBOL return processing programs from the mainframe to a cloud platform.
   We recompiled several thousand programs and replaced the job scheduler. I signed off each batch cycle before it moved.
   The last program left the mainframe in August 2022.""")],
 3: [J(AID, "Program lead", "2019-02", "2021-12", """I led the move of the loan servicing mainframe into a commercial cloud.
   I planned the waves and ran the weekly go or no-go meeting. We finished in December 2021 and the old machine was returned.""")],
 4: [J(RAIL, "Cloud lead", "2022-01", "2025-06", """I led the move of our inspection web servers from the agency's own data center into the cloud.
   These were Linux and Windows virtual machines, not mainframe workloads. I set the landing zone and ran the migration waves.
   All forty servers were moved by June 2025.""")],
 5: [J(WATER, "Systems engineer", "2022-05", "2024-09", """I supported the migration of the water records mainframe to the cloud.
   The migration lead worked for another firm and made the decisions. I wrote test scripts and checked batch outputs for them.
   The move was completed in autumn 2024.""")],
 6: [J(CDO, "Delivery manager", "2021-05", "2023-10", """I was in charge of lifting the decades-old duty assessment batch system off the big iron and onto hosted virtual servers in a government cloud.
   I chose the order of the jobs and owned the weekend we flipped over. By October 2023 the big iron was powered down for good.""")],
 7: [J(WATER, "Migration manager", "2019-06", "2022-01", """I led the transfer of the gauge station mainframe applications to a cloud platform.
   I ran the parallel period and decided when results matched well enough. We completed the move in January 2022.""")],
 8: [J(JLC, "Security lead", "2023-04", "2025-10", """I personally led the authorization package for a supply system categorized as high impact.
   I wrote the system security plan with my team, drove the control testing and briefed the authorizing official.
   The authorization to operate was granted in September 2025."""),
     J(IDS, "Network engineer", "2018-01", "2020-06", """I ran switches and firewalls for the disease surveillance laboratories.
   I did the network operations work on the night shift. I configured the monitoring tools and answered outages.""")],
 9: [J(PW, "Information system security officer", "2022-02", "2025-03", """I led the security approval for the department's grant payment system, which was categorized moderate impact.
   I owned the package from the first control to the final briefing. The authorizing official signed the ATO in March 2025.
   The department has renewed it once since then.""")],
 10: [J(RCS, "Security lead", "2021-01", "2024-05", """I led the preparation of the authorization package for a clinic records system rated high impact.
   We completed the security plan and testing. Approval was never given, because the program was cancelled before the authorizing official signed.
   I handed the binder to the program office in May 2024.""")],
 11: [J(IDS, "Security analyst", "2023-01", "2026-04", """I supported the high impact authorization to operate for the laboratory data platform.
   Our security lead ran it and spoke to the authorizing official. My part was gathering evidence and updating control statements.
   The ATO was granted in early 2026.""")],
 12: [J(AOC, "Planning officer", "2019-03", "2022-03", """I led the daily ATO cycle at the air operations center, which is the air tasking order.
   My cell turned commander priorities into the next day's sorties. It was a high tempo job where a mistake could do severe harm."""),
      J(IDS, "Program analyst", "2022-04", "2025-01", """I tracked milestones and budgets for a health surveillance program.
   I prepared the monthly review slides. I worked with the security team but did no security work myself.""")],
 13: [J(TPC, "Security manager", "2019-03", "2021-07", """I led a high impact taxpayer system through to a granted authorization to operate.
   I ran the control assessment response and defended the plan of action. The authorizing official approved it in July 2021.""")],
 14: [J(FRO, "Cyber lead", "2018-05", "2022-02", """I led the ATO for a maintenance scheduling system rated moderate impact.
   I managed the whole package and answered the assessor's findings. Approval was granted in 2021 and I stayed on for monitoring.""")],
 15: [J(RAIL, "Security assessor", "2020-03", "2023-02", """I carried out security assessments of the track inspection systems.
   I tested the controls myself, interviewed the system owners and wrote the assessment reports.
   I did not own the authorization package.""")],
 16: [J(RCS, "Program manager", "2022-03", "2025-08", """My contractor ran the authorization to operate for our telehealth system, which was rated high impact.
   I was the client side manager and paid their invoices. The approval was granted in 2025, and it was their work and not mine.""")],
 17: [J(WBA, "Assessment team lead", "2024-01", "2026-08", """I led independent security assessments of benefit systems.
   I planned the testing, led a team of four assessors and signed the reports that went to the authorizing official.""")],
 18: [J(AID, "Security assessor", "2017-02", "2019-11", """I performed security assessments of the student aid web systems.
   I ran the scans, tested the access controls by hand and wrote up the findings.""")],
 19: [J(IDS, "Junior analyst", "2022-06", "2025-05", """I supported security assessments done by a senior assessor.
   I collected screenshots and booked interviews. I did not test controls on my own.""")],
 20: [J(AID, "Service desk manager", "2016-01", "2018-12", """I managed the help desk for about 60,000 borrowers and school staff who used our portal.
   I set the staffing rota and owned the response targets."""),
      J(WBA, "Help desk manager", "2018-07", "2021-06", """At the same time as the end of my student aid contract I took over running the benefits help desk.
   It served 80,000 users. I led the supervisors and reported call figures each week.""")],
 21: [J(CDO, "Support manager", "2019-01", "2021-12", """I ran the trader help desk, which served 55,000 registered users.
   I led the shift leads and set escalation rules."""),
      J(TPC, "Service desk lead", "2020-01", "2022-12", """Alongside my other client I led the help desk for tax preparers, some 70,000 users.
   I was accountable for its targets and its staff.""")],
 22: [J(FRO, "Help desk manager", "2015-01", "2021-12", """I managed the help desk for the readiness reporting system.
   It served about 40,000 users. I ran it for seven years and rebuilt the ticket categories twice.""")],
 23: [J(RAIL, "Service manager", "2017-03", "2022-02", """I was responsible for running the service desk that supported 52,000 users across rail operators and inspectors.
   I led its managers and held the service levels. I handed over at the end of February 2022.""")],
 24: [J(WBA, "Senior technician", "2014-02", "2024-03", """I worked tier two on the benefits help desk, which served 200,000 users.
   I fixed the harder tickets and wrote knowledge articles. The desk was run by a manager from another firm; I supported it.""")],
 25: [J(IDS, "Help desk director", "2018-01", "2020-12", """I directed the help desk for state and county reporters, 90,000 users in all.
   I led four team leads and owned the budget."""),
      J(RCS, "Help desk manager", "2022-01", "2024-01", """I ran the clinic help desk for 65,000 users.
   I was the accountable manager for staffing, targets and the night cover.""")],
 26: [J(TPC, "Call center manager", "2012-01", "2016-12", """I led the technical help desk for e-filing, serving at least 50,000 users.
   I was the manager of record for five full years.""")],
 27: [J(WBA, "Data conversion lead", "2020-02", "2022-09", """I led the conversion of benefits records from the old hierarchical database into the new platform.
   I designed the reconciliation so that every record count matched, and I signed the final report.
   The conversion was completed in September 2022.""")],
 28: [J(AID, "Data lead", "2023-01", "2025-02", """I led the conversion of loan records from a legacy database.
   I wrote the mapping rules and ran the mock conversions. All records were converted by February 2025.""")],
 29: [J(RCS, "Capture manager", "2021-04", "2023-06", """I wrote the bid to convert the clinic benefits records from the legacy database.
   I led the proposal team and priced the work. We lost, so the conversion was done by someone else.""")],
 30: [J(CPO, "Conversion manager", "2019-01", "2020-12", """I led the conversion of claimant benefit files out of a legacy database for the claims processing office.
   I ran three trial loads and resolved every mismatch. The conversion finished in December 2020.""")],
 31: [J(BDO, "Data analyst", "2024-02", "2026-06", """I supported the conversion of benefits records.
   The data lead made the decisions. I profiled source tables and logged defects for them.""")],
 32: [J(IDS, "Accessibility tester", "2022-08", "2026-09", """I tested our public data pages with screen readers and keyboard only.
   I did the testing myself, logged each barrier and retested the fixes before release.""")],
 33: [J(AID, "Accessibility lead", "2020-01", "2023-08", """I led accessibility testing of the public application forms.
   I set the test plan, led two testers and decided whether a release could ship.""")],
 34: [J(WATER, "Test engineer", "2024-03", "present", """I do functional and load testing of the water data website.
   I write automated tests for the search pages. I have not done accessibility work.""")],
 35: [J(CDO, "Quality manager", "2021-02", "2022-07", """I reviewed the accessibility test reports that a vendor produced.
   I checked that the findings had owners. I did not test anything myself.""")],
 36: [J(TPC, "Accessibility program lead", "2018-03", "2019-10", """I led the accessibility testing program for the public filing pages.
   I ran test sessions with screen reader users and owned the defect list.""")],
 37: [J(RCS, "Migration lead", "2021-09", "2023-06", """I led the migration of the rural claims mainframe to a government cloud.
   I owned the cutover and the rollback plan. The move was completed in June 2023."""),
      J(WBA, "Acquisition advisor", "2025-02", "2026-06", """I helped the Wellness Benefits Administration write the work statement for moving its benefits records off the mainframe.
   I drafted the task descriptions and advised on the key personnel wording. The request for proposals went out after my contract ended.""")],
 38: [J(IDS, "Continuity lead", "2023-02", "2025-09", """I led disaster recovery for the surveillance platform.
   I wrote the recovery plan, ran the failover exercises and fixed what they exposed.""")],
 39: [J(JLC, "Recovery manager", "2019-04", "2022-01", """I led disaster recovery planning and exercises for the logistics systems.
   I owned the recovery site and reported exercise results to the command. My last exercise was in January 2022.""")],
 40: [J(TPC, "Backup engineer", "2021-01", "2024-06", """I did the disaster recovery work for the tax databases as a hands-on engineer.
   I configured replication and ran restores. A recovery manager led the program.""")],
 41: [J(CDO, "Warehouse lead", "2020-03", "2023-05", """I led the build of the duty data warehouse.
   I designed the dimensional model and led six developers until it was in daily use.""")],
 42: [J(RAIL, "Data architect", "2016-02", "2018-08", """I led the design and build of the incident data warehouse for rail safety.
   I chose the model and ran the team that loaded it.""")],
 43: [J(WBA, "ETL developer", "2023-03", "present", """I support the benefits data warehouse.
   I write load jobs that the warehouse lead assigns to me.""")],
 44: [J(RCS, "Identity lead", "2022-01", "2025-04", """I led identity and access management for clinic staff, about 30,000 users.
   I designed single sign-on and the role model and managed the rollout.""")],
 45: [J(FRO, "Identity program manager", "2023-03", "present", """I lead the identity and access management program serving 120,000 users.
   I own the credential lifecycle, the access reviews and the team that runs them.""")],
 46: [J(AID, "Identity engineer", "2019-01", "2021-05", """I did the integration work for single sign-on in the student portal.
   I built the connectors and tested logins.""")],
 47: [J(IDS, "DevOps lead", "2024-01", "present", """I lead the build and release pipeline for the reporting applications.
   I designed the pipeline, added the security scans and coach the development teams on it.""")],
 48: [J(CDO, "Build engineer", "2018-06", "2020-09", """I maintained parts of the continuous delivery pipeline.
   I wrote build scripts under the platform lead.""")],
 49: [J(RAIL, "Cloud operations manager", "2021-07", "2026-03", """I led cloud operations for the inspection platform.
   I ran the on-call rota, the cost reviews and the patching calendar for the whole environment.""")],
 50: [J(WATER, "Cloud operator", "2019-08", "2022-10", """I did day to day cloud operations: patching, alerts and access requests.
   An operations manager set the priorities.""")],
 51: [J(WBA, "Training manager", "2022-03", "2024-07", """I led user training for the new benefits screens, reaching 5,000 caseworkers.
   I built the course plan and managed the trainers.""")],
 52: [J(AID, "Trainer", "2015-04", "2017-09", """I delivered classroom training to school staff.
   I taught the modules that our training manager wrote.""")],
 53: [J(TPC, "Records manager", "2018-01", "2023-12", """I led records management for the processing center.
   I set retention schedules, directed the records clerks and passed two inventory reviews.""")],
 54: [J(PW, "Records analyst", "2020-02", "2021-11", """I did records management work at department headquarters.
   I indexed files, applied the retention schedules and prepared disposal lists.""")],
 55: [J(JLC, "Network operations chief", "2017-01", "2025-06", """I led network operations for the command.
   I directed the operations floor, approved changes and ran the outage bridge.""")],
 56: [J(IDS, "Analytics lead", "2023-05", "present", """I lead data analytics for outbreak reporting.
   I set the questions, review the models and lead five analysts.""")],
 57: [J(WATER, "Analyst", "2021-02", "2023-09", """I did data analytics on flow records.
   I built dashboards and ran regressions for the hydrologists.""")],
 58: [J(TPC, "Continuity manager", "2019-05", "2023-06", """I led disaster recovery for the payment systems of the tax center.
   I ran the yearly failover and owned the recovery objectives."""),
      J(RAIL, "Acquisition advisor", "2025-01", "2026-05", """I helped the Rail Safety Agency draft the work statement for its disaster recovery services.
   I wrote the task descriptions and the staffing requirements before the request went out.""")],
}

FILLER = [
 ("Program analyst", ["I kept the schedule and the risk log for {office}.", "I prepared briefing material for the program review each month.",
   "I followed up on actions until they closed.", "I learned how that office makes decisions.", "I worked closely with the budget staff."]),
 ("Software developer", ["I wrote service code in Java and Python for an internal case tool at {office}.", "I fixed defects that users reported.",
   "I added unit tests where there were none.", "I took part in code review every day.", "I wrote the interface documentation."]),
 ("Contract specialist", ["I administered task orders supporting {office}.", "I tracked deliverables and invoices.",
   "I drafted modifications for the contracting officer.", "I kept the file ready for audit.", "I answered vendor questions about reporting dates."]),
 ("Business analyst", ["I collected requirements from caseworkers and managers at {office}.", "I wrote user stories and acceptance checks.",
   "I mapped how a claim or request moved between teams.", "I ran workshops when two groups disagreed.", "I kept the backlog in order."]),
 ("Project manager", ["I managed a small delivery team working for {office}.", "I planned releases and reported status to the client.",
   "I hired two people and onboarded them.", "I negotiated scope when the money changed.", "I closed the project with a lessons note."]),
 ("Database administrator", ["I looked after the production databases of {office}.", "I tuned slow queries and planned maintenance windows.",
   "I applied vendor patches after testing them.", "I wrote the monthly capacity note.", "I worked with developers on schema changes."]),
 ("Systems analyst", ["I documented interfaces between the older systems at {office}.", "I traced where each data field came from.",
   "I reviewed change requests for side effects.", "I supported testers during releases.", "I kept the system diagrams current."]),
]
OFFICES = [WBA, IDS, RCS, JLC, FRO, TPC, CDO, RAIL, WATER, AID]


def month(n):
    return f"{n // 12}-{n % 12 + 1:02d}"


def main():
    rng = random.Random(27)
    people = []
    for i, name in enumerate(NAMES, 1):
        jobs = [dict(j) for j in KEY.get(i, [])]
        want = 4 if i % 2 else 3
        cursor = 2006 * 12 + rng.randrange(12)
        while len(jobs) < want:
            role, pool = rng.choice(FILLER)
            office = rng.choice(OFFICES)
            length = rng.randrange(14, 30)
            text = " ".join(s.format(office="the " + office) for s in rng.sample(pool, rng.randrange(3, 6)))
            if "the " + office not in text:
                text = pool[0].format(office="the " + office) + " " + " ".join(
                    s for s in rng.sample(pool[1:], 2))
            jobs.append(J(office, role, month(cursor), month(cursor + length), text))
            cursor += length + rng.randrange(1, 4)
        pid = f"p{i:02d}"
        for n, job in enumerate(jobs):
            job["id"] = f"{pid}-{'abcde'[n]}"
            job["employer"] = rng.choice(EMPLOYERS)
        people.append({"id": pid, "name": name, "jobs": sorted(jobs, key=lambda j: j["start"])})
    out = Path(__file__).parent.parent / "data" / "network.json"
    out.write_text(json.dumps({"people": people}, indent=1) + "\n")
    print(len(people), "people,", sum(len(p["jobs"]) for p in people), "jobs")


if __name__ == "__main__":
    main()
