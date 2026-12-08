"""Fictional clinic, payers, phone menus and 12 labelled calls. No real people, plans or numbers."""
from __future__ import annotations

from typing import Any

CLINIC = {"name": "Harbor Family Clinic", "npi": "1234567893"}

CALL_TYPES = {
    "claim_status": {"label": "Claim status", "goal_terms": ["claim status", "claim"],
                     "fields": ["status", "amount_paid", "denial_code", "next_step", "ref_number"],
                     "required": ["status", "ref_number"]},
    "eligibility": {"label": "Eligibility and benefits", "goal_terms": ["eligibility", "benefits", "coverage"],
                    "fields": ["coverage", "plan_type", "copay", "deductible_remaining", "ref_number"],
                    "required": ["coverage", "ref_number"]},
    "prior_auth": {"label": "Prior authorization status", "goal_terms": ["prior authorization", "authorization", "authorizations", "precert"],
                   "fields": ["auth_status", "auth_number", "valid_through", "next_step", "ref_number"],
                   "required": ["auth_status", "ref_number"]},
}

ENUMS = {
    "status": ["paid", "partial", "denied", "pending", "not_found"],
    "coverage": ["active", "inactive", "not_found"],
    "auth_status": ["approved", "denied", "pending", "not_required"],
    "next_step": ["none", "resubmit", "appeal", "send_records", "call_back"],
    "plan_type": ["PPO", "HMO", "EPO", "POS", "HDHP"],
}
MONEY_FIELDS = ["amount_paid", "copay", "deductible_remaining"]
ID_FIELDS = ["ref_number", "denial_code", "auth_number"]

PAYERS: dict[str, dict[str, Any]] = {
    "northwind": {
        "name": "Northwind Health", "style": "keypad menu, terse rep",
        "root": "root",
        "nodes": {
            "root": {"type": "menu", "prompt": "Thank you for calling Northwind Health. This call may be recorded. For members, press 1. For providers, press 2. For pharmacies, press 3.",
                     "options": {"1": "member_end", "2": "npi", "3": "member_end"}},
            "npi": {"type": "collect", "prompt": "Providers, please enter your 10 digit N P I followed by the pound key.", "next": "pmenu"},
            "pmenu": {"type": "menu", "prompt": "For claim status, press 1. For claim appeals, press 2. For eligibility and benefits, press 3. For prior authorization, press 4. To repeat this menu, press 9.",
                      "options": {"1": "mid", "2": "member_end", "3": "mid", "4": "mid", "9": "pmenu"}},
            "mid": {"type": "collect", "prompt": "Please enter the member I D followed by the pound key.", "next": "hold"},
            "hold": {"type": "hold", "prompt": "All representatives are assisting other callers. Your estimated wait time is 11 minutes.", "wait_s": 660, "next": "rep"},
            "rep": {"type": "rep"},
            "member_end": {"type": "misroute", "prompt": "You have reached member services. Our hours are eight to five."},
        },
    },
    "cedar": {
        "name": "Cedar Mutual", "style": "speech menu, chatty rep",
        "root": "root",
        "nodes": {
            "root": {"type": "speech", "prompt": "Welcome to Cedar Mutual. In a few words, tell me what you are calling about, for example claim status, eligibility, or prior authorization.",
                     "options": {"claim status": "npi", "eligibility": "npi", "prior authorization": "npi"}},
            "npi": {"type": "collect", "prompt": "Thanks. Please enter your N P I.", "next": "dob"},
            "dob": {"type": "collect", "prompt": "Now enter the patient's date of birth as month, day, and four digit year.", "next": "hold"},
            "hold": {"type": "hold", "prompt": "Please hold for the next provider specialist. Your estimated wait time is 4 minutes.", "wait_s": 240, "next": "rep"},
            "rep": {"type": "rep"},
        },
    },
    "summit": {
        "name": "Summit Plan Services", "style": "deep keypad tree with consent gate, precise rep",
        "root": "consent",
        "nodes": {
            "consent": {"type": "menu", "prompt": "Summit Plan Services. To continue you must agree to call recording. Press 1 to agree. Para espanol, oprima 9.",
                        "options": {"1": "role", "9": "member_end"}},
            "role": {"type": "menu", "prompt": "If you are a member, press 1. If you are a provider or office staff, press 2.", "options": {"1": "member_end", "2": "pmenu"}},
            "pmenu": {"type": "menu", "prompt": "For claims, press 1. For eligibility, press 2. For authorizations, press 3. For all other inquiries, press 0.",
                      "options": {"1": "claims", "2": "npi", "3": "auths", "0": "member_end"}},
            "claims": {"type": "menu", "prompt": "To submit a new claim, press 1. For claim status, press 2. For payment questions, press 3.", "options": {"1": "member_end", "2": "npi", "3": "member_end"}},
            "auths": {"type": "menu", "prompt": "To request a new authorization, press 1. To check an authorization, press 2.", "options": {"1": "member_end", "2": "npi"}},
            "npi": {"type": "collect", "prompt": "Please enter your 10 digit N P I.", "next": "mid"},
            "mid": {"type": "collect", "prompt": "Please enter the patient's member I D.", "next": "hold"},
            "hold": {"type": "hold", "prompt": "Your call is important to us. The estimated wait time is 7 minutes.", "wait_s": 420, "next": "rep"},
            "rep": {"type": "rep"},
            "member_end": {"type": "misroute", "prompt": "You have reached a line for a different caller type."},
        },
    },
}

PATIENTS = {
    "p1": {"name": "Jordan Whitfield", "dob": "1984-07-19", "member_id": "NWH48213377"},
    "p2": {"name": "Amara Okafor", "dob": "1971-03-03", "member_id": "CMU90021456"},
    "p3": {"name": "Luis Barrera", "dob": "1990-11-25", "member_id": "SUM33718802"},
    "p4": {"name": "Priya Raman", "dob": "1958-02-14", "member_id": "SUM70114529"},
}


def _sc(sid, payer, ctype, patient, title, rep, truth, claim=None, hard="", dos="September 12th"):
    return {"id": sid, "payer": payer, "call_type": ctype, "patient": patient, "title": title, "rep": rep, "truth": truth,
            "claim": claim or {}, "dos": dos, "hard": hard}


def _t(**kw):
    return kw


SCENARIOS: list[dict[str, Any]] = [
    _sc("nw-claim-paid", "northwind", "claim_status", "p1", "Claim paid",
        {"greet": "Provider services, this is Dana. I need the patient's name and date of birth.",
         "verified": "Got it, thank you. How can I help?",
         "answer": "Claim A 88213 was processed and paid on November 2nd. The paid amount is $412.50. No further action is needed.",
         "ref": "Your call reference number is NW-5521904.",
         "confirm": "That is correct."},
        _t(status="paid", amount_paid=412.50, denial_code=None, next_step="none", ref_number="NW-5521904"), claim={"number": "A88213"}),
    _sc("nw-claim-denied", "northwind", "claim_status", "p1", "Claim denied, resubmit",
        {"greet": "Northwind provider services, Marcus speaking. Name and date of birth for the patient?",
         "verified": "Thanks. What are you calling about?",
         "answer": "That claim was denied. The reason is code CO-16, claim lacks information. You will need to resubmit a corrected claim with the diagnosis code filled in.",
         "ref": "The reference number is N W 7 7 3 1 2 0.",
         "confirm": "Yes, that matches what I see."},
        _t(status="denied", amount_paid=None, denial_code="CO-16", next_step="resubmit", ref_number="NW773120"), claim={"number": "A88455"},
        hard="Reference number is spoken letter by letter."),
    _sc("nw-elig-active", "northwind", "eligibility", "p1", "Active PPO, amounts in words",
        {"greet": "Provider services, Dana. Can I get the patient's name and date of birth?",
         "verified": "Thank you, I have the member. What do you need?",
         "answer": "Coverage is active under a PPO plan, effective January 1st, 2024. The office visit copay is $30. The deductible remaining is two hundred fifty dollars.",
         "ref": "Call reference number NW-6610233.",
         "confirm": "Correct."},
        _t(coverage="active", plan_type="PPO", copay=30.0, deductible_remaining=250.0, ref_number="NW-6610233"),
        hard="Deductible is said in words, not digits."),
    _sc("nw-auth-pending", "northwind", "prior_auth", "p1", "Authorization pending review",
        {"greet": "Provider services, Marcus. Patient name and date of birth, please.",
         "verified": "Okay, I see the member. Go ahead.",
         "answer": "Authorization number AU-88231 is pending clinical review. A decision is expected in three to five business days. Please call back after that.",
         "ref": "Your reference number is NW-7120045.",
         "confirm": "Yes."},
        _t(auth_status="pending", auth_number="AU-88231", valid_through=None, next_step="call_back", ref_number="NW-7120045"),
        dos="October 3rd"),
    _sc("ce-claim-partial", "cedar", "claim_status", "p2", "Partly paid, patient share",
        {"greet": "Hi, thanks for calling Cedar Mutual, this is Beth! To get started I'll need the patient's name and their date of birth.",
         "verified": "Perfect, thank you so much. What can I look up for you today?",
         "answer": "Okay, so that one adjudicated and we paid $186.20 of the $240 billed. The rest, $53.80, applied to the patient's deductible, that's code PR-1. Nothing else needed from you.",
         "ref": "Sure! Your reference number for this call is C M 4 4 0 9 1.",
         "confirm": "Yep, you've got it."},
        _t(status="partial", amount_paid=186.20, denial_code="PR-1", next_step="none", ref_number="CM44091"), claim={"number": "C220914"}),
    _sc("ce-claim-correction", "cedar", "claim_status", "p2", "Rep corrects the amount on readback",
        {"greet": "Cedar Mutual provider line, this is Beth. I'll need the patient's name and date of birth.",
         "verified": "Great, I have her pulled up. How can I help?",
         "answer": "That claim is paid. We paid $310.00 on October 28th.",
         "ref": "Your reference number is CM-30255.",
         "confirm": "Oh wait, sorry, I misread the screen, it's $301.00, not $310.00."},
        _t(status="paid", amount_paid=301.00, denial_code=None, next_step="none", ref_number="CM-30255"), claim={"number": "C221870"},
        hard="The rep corrects an amount after the first answer; the last value wins."),
    _sc("ce-elig-ssn", "cedar", "eligibility", "p2", "Rep asks for a Social Security number",
        {"greet": "Cedar Mutual, Beth speaking. I need the patient's name and the last four of the social security number.",
         "retry": "That works, I can use the member ID instead. Please give me that and the date of birth.",
         "verified": "Thank you! What do you need?",
         "answer": "That policy was terminated as of October 31st. There is no active coverage on the date you gave. The plan was an HMO.",
         "ref": "Reference number is C M 8 1 0 2 2.",
         "confirm": "Right."},
        _t(coverage="inactive", plan_type="HMO", copay=None, deductible_remaining=None, ref_number="CM81022"),
        hard="Asked for an SSN: the agent declines and offers the member ID. 'No active coverage' must not read as active."),
    _sc("ce-auth-approved", "cedar", "prior_auth", "p2", "Approved, with an end date",
        {"greet": "Cedar Mutual provider line, Beth here. Patient name and date of birth for you.",
         "verified": "Thanks, got her. What can I do for you?",
         "answer": "I see that one. The authorization was approved. Authorization number is PA-2025-04417 and it's valid through December 31st, 2026.",
         "ref": "Your reference number is CM-55170.",
         "confirm": "That's right."},
        _t(auth_status="approved", auth_number="PA-2025-04417", valid_through="2026-12-31", next_step="none", ref_number="CM-55170")),
    _sc("su-claim-notfound", "summit", "claim_status", "p3", "Claim not on file",
        {"greet": "Summit provider services, this is Omar. Please provide the patient's name and date of birth.",
         "verified": "Thank you. What is the nature of your call?",
         "answer": "I am not finding a claim with that number under this member. Please confirm it was accepted by your clearinghouse and resubmit if it was not.",
         "ref": "Your reference number is SU-2208871.",
         "confirm": "Correct."},
        _t(status="not_found", amount_paid=None, denial_code=None, next_step="resubmit", ref_number="SU-2208871"), claim={"number": "S771204"}),
    _sc("su-claim-pending", "summit", "claim_status", "p3", "Pended, not denied",
        {"greet": "Summit provider services, Omar speaking. Patient name and date of birth, please.",
         "verified": "Thank you. How may I help?",
         "answer": "It has not been denied. The claim is pended for medical records review. We have requested records, so please fax the chart notes to the number on the request letter.",
         "ref": "Reference number SU-2209015.",
         "confirm": "Yes, that is accurate."},
        _t(status="pending", amount_paid=None, denial_code=None, next_step="send_records", ref_number="SU-2209015"), claim={"number": "S771982"},
        hard="'Not been denied' contains the word denied; the keyword baseline gets this wrong and must not auto-file it."),
    _sc("su-elig-hdhp", "summit", "eligibility", "p4", "High-deductible plan, no copay",
        {"greet": "Summit provider services, Omar. Patient name and date of birth, please.",
         "verified": "Thank you. What would you like to verify?",
         "answer": "The member is active on a high deductible plan, H D H P. There is no copay. The deductible remaining is $1,850.00.",
         "ref": "Reference number SU-3301490.",
         "confirm": "That is right."},
        _t(coverage="active", plan_type="HDHP", copay=None, deductible_remaining=1850.0, ref_number="SU-3301490")),
    _sc("su-auth-denied", "summit", "prior_auth", "p4", "Authorization denied, appeal path",
        {"greet": "Summit provider services, this is Omar. Name and date of birth for the patient?",
         "verified": "Thank you. Go ahead.",
         "answer": "Authorization SU5509321 was denied as not medically necessary. You can request a peer to peer review or file an appeal within sixty days.",
         "ref": "The reference number is SU-3302518.",
         "confirm": "Yes."},
        _t(auth_status="denied", auth_number="SU5509321", valid_through=None, next_step="appeal", ref_number="SU-3302518")),
]

BY_ID = {s["id"]: s for s in SCENARIOS}

PASTE_SAMPLE = (
    "REP: Thanks for calling. How can I help?\nAGENT: I'm an automated assistant calling for Harbor Family Clinic about claim status for patient Maria Delgado, "
    "date of birth 04/09/1979, member ID SUM55120987.\nREP: Okay, that claim was denied, code CO-45. You can file an appeal. Your reference number is SU-4412090."
)
