"""Writes the reading prompts: the texts and the allowed fields, nothing else."""
import json
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"

KINDS = """Kinds of work (use only these names; pick the most specific one that the text supports):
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
  database_administration, systems_analysis"""

REQUIREMENT_FIELDS = """{"solicitation": "s1", "office": "the issuing office as written", "number": 1,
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
 "min_years": null or a whole number of years of that work in all}"""

JOB_FIELDS = """{"job": "p01-a", "facts": [
 {"kind": "one kind of work",
  "part": "led" (was in charge of it) | "did" (did the work themselves) | "supported" (helped someone else who was in charge) | "reviewed" (only read or checked others' results),
  "outcome": "completed" | "granted" (an approval was given) | "not_granted" | "lost" (a bid that was lost) | "by_contractor" (another firm did it) | "ongoing" | "not_stated",
  "impact": null or "high" | "moderate" | "low" (only if the text states it),
  "users": null or the number of users the text states,
  "quote": "one or more whole sentences copied letter for letter from the job text that show this"}]}"""

JOB_HEAD = f"""Read each job below and record what the person did in that job, and only in that job.
A job may have no fact, one fact or several. Record only what the sentences say. Every quote must be
copied letter for letter from that job's text. Read abbreviations in their context.

{KINDS}

Answer with JSON only: a list with one object for each job, in this shape:
{JOB_FIELDS}
"""

SOL_HEAD = f"""Read the solicitations and amendments below.
For each solicitation list every requirement about what a named key person must have done.
Also list every other sentence that contains "shall", "must" or "at a minimum" and is not one of those
requirements, with a short reason why it is not about a person's experience.
For each amendment give the change, and read the revised requirement again.

{KINDS}

Answer with JSON only:
{{"requirements": [ one object per requirement:
{REQUIREMENT_FIELDS} ],
 "other_sentences": [{{"solicitation": "s1", "quote": "copied letter for letter", "reason": "..."}}],
 "amendments": [{{"solicitation": "s1", "amendment": 1, "old": "the words replaced, letter for letter",
   "new": "the new words, letter for letter", "requirement": the revised requirement object, its quote being the new sentence}}]}}
"""


def main():
    out = DATA / "prompts"
    docs = [f"===== {n}.txt =====\n{(DATA / 'solicitations' / (n + '.txt')).read_text()}"
            for n in ["s1", "a1", "a2"] + [f"s{i}" for i in range(2, 9)]]
    (out / "solicitations.md").write_text(SOL_HEAD + "\na1 is amendment 1 and a2 is amendment 2 of s1.\n\n" + "\n".join(docs))
    jobs = [j for p in json.loads((DATA / "network.json").read_text())["people"] for j in p["jobs"]]
    for i in range(0, len(jobs), 30):
        body = "\n".join(
            f"--- job {j['id']}\nagency served: {j['office']}\nrole: {j['role']}\nmonths: {j['start']} to {j['end']}\n"
            f"text: {j['text']}\n" for j in jobs[i:i + 30])
        (out / f"jobs_{i // 30 + 1}.md").write_text(JOB_HEAD + "\n" + body)


if __name__ == "__main__":
    main()
