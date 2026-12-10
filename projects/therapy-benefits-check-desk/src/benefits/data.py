"""Made-up cases: the text read off an insurance card, the insurer's benefits page, and the intake note."""

from __future__ import annotations


def card(plan: str, member: str, copay: str) -> str:
    return f"{plan}\nMember ID: {member}\nTherapy visit copay: ${copay}\nProvider services: 800-555-0100"


def page(*lines: str) -> str:
    return "\n".join(("Eligibility and benefits - outpatient therapy", *lines))


def _case(cid, title, blurb, card_text, page_text, intake, expect, **truth):
    return {"id": cid, "title": title, "blurb": blurb, "card": card_text, "page": page_text,
            "intake": intake, "expect": expect, "truth": truth}


CASES = [
    _case("clean", "Everything agrees", "Card and insurer page say the same thing. The check files itself.",
          card("Northfield Health PPO", "NFH4821907", "25"),
          page("Member ID: NFH4821907", "Coverage status: Active", "Outpatient therapy copay: $25",
               "Deductible remaining: $0", "Therapy visits remaining this year: 22",
               "Prior authorization: Not required"),
          "New patient, speech therapy, referred by pediatrician.", "file",
          member_id="NFH4821907", status="active", copay="25", deductible="0", visits="22",
          prior_auth="not required", other_coverage="none"),
    _case("stale-card", "The card is out of date", "The card still shows last year's copay.",
          card("Northfield Health PPO", "NFH7730012", "20"),
          page("Member ID: NFH7730012", "Coverage status: Active", "Outpatient therapy copay: $40",
               "Deductible remaining: $350", "Therapy visits remaining this year: 30",
               "Prior authorization: Not required"),
          "Returning patient, occupational therapy.", "person",
          member_id="NFH7730012", status="active", copay=None, deductible="350", visits="30",
          prior_auth="not required", other_coverage="none"),
    _case("hedged-auth", "\"Authorization may be required\"", "The insurer page will not commit. Someone has to call.",
          card("Cedar Mutual HMO", "CM55019324", "30"),
          page("Member ID: CM55019324", "Coverage status: Active", "Outpatient therapy copay: $30",
               "Deductible remaining: $120", "Therapy visits remaining this year: 20",
               "Prior authorization: May be required after visit 12, call to confirm"),
          "Physical therapy after knee surgery, 16 visits planned.", "person",
          member_id="CM55019324", status="active", copay="30", deductible="120", visits="20",
          prior_auth=None, other_coverage="none"),
    _case("auth-required", "Authorization required", "A clear yes. The check files and opens the authorization packet.",
          card("Cedar Mutual HMO", "CM60044871", "35"),
          page("Member ID: CM60044871", "Coverage status: Active", "Outpatient therapy copay: $35",
               "Deductible remaining: $0", "Therapy visits remaining this year: 12",
               "Prior authorization: Required", "Documents required: referral, plan of care, progress note"),
          "Speech therapy. Attached: referral, plan of care.", "file",
          member_id="CM60044871", status="active", copay="35", deductible="0", visits="12",
          prior_auth="required", other_coverage="none"),
    _case("smudged-card", "Smudged card photo", "One character of the member ID cannot be read and the page does not repeat it.",
          card("Harbor Plan EPO", "HP90?31556", "15"),
          page("Coverage status: Active", "Outpatient therapy copay: $15", "Deductible remaining: $75",
               "Therapy visits remaining this year: 40", "Prior authorization: Not required"),
          "Occupational therapy intake by phone.", "person",
          member_id=None, status="active", copay="15", deductible="75", visits="40",
          prior_auth="not required", other_coverage="none"),
    _case("hidden-coverage", "Terminated, but there is a second plan", "The plan on the card ended. The intake note mentions another one.",
          card("Northfield Health PPO", "NFH1188420", "25"),
          page("Member ID: NFH1188420", "Coverage status: Terminated 10/31/2026"),
          "Mother says he is also covered under his father's plan, Lakeside Health, since November.", "person",
          member_id="NFH1188420", status="inactive", copay=None, deductible=None, visits=None,
          prior_auth=None, other_coverage="Lakeside Health"),
    _case("visits-missing", "Visit limit not shown", "The page leaves out how many visits are left. Do not guess.",
          card("Harbor Plan EPO", "HP22470913", "20"),
          page("Member ID: HP22470913", "Coverage status: Active", "Outpatient therapy copay: $20",
               "Deductible remaining: $500", "Therapy visit limit: 30 per year",
               "Prior authorization: Not required"),
          "Physical therapy, back pain.", "person",
          member_id="HP22470913", status="active", copay="20", deductible="500", visits=None,
          prior_auth="not required", other_coverage="none"),
]
BY_ID = {c["id"]: c for c in CASES}
