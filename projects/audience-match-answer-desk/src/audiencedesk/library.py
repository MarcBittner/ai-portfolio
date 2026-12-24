"""The invented client's project documents, and the questions used to score retrieval."""
from __future__ import annotations

# (id, title, who may read it, sections)
DOCS = [
    ("consent", "Email consent policy (current)", "client", [
        ("Who may be emailed", "A customer is allowed to receive email only after opting in, and only while no "
         "connected system records an opt-out. One opt-out in any system wins over an opt-in in another."),
        ("Timing", "An opt-out must be honoured within 24 hours. The nightly load applies it to every audience "
         "before the morning send."),
    ]),
    ("consent-old", "Email consent policy (replaced)", "agency", [
        ("Who may be emailed", "Replaced document. It said the most recent record decided consent, so a newer "
         "opt-in overrode an older opt-out. Do not use it."),
    ]),
    ("spring", "Spring seed campaign brief", "client", [
        ("Audience", "Loyalty members who viewed the seeds or raised beds pages in the last 30 days and may be "
         "emailed. Exclude anyone who bought a raised bed this season."),
        ("Goal and budget", "The goal is repeat purchases from Grower and Orchard members. The media budget is "
         "18,000 dollars across March and April."),
        ("Holdout", "Keep ten percent of the audience unsent as a holdout, so the lift can be measured."),
    ]),
    ("workshops", "Workshop sign-up campaign brief", "client", [
        ("Audience", "Customers within driving distance of a store who visited the workshops page. Seedling "
         "members are included."),
        ("Success measure", "Sign-ups per thousand emails sent. Opens are not counted as success."),
    ]),
    ("matching", "Customer matching rules", "client", [
        ("Joined automatically", "Records join when HubSpot carries the Salesforce id, when emails match, when "
         "phone and surname match, or when a website visitor signed in with a known email."),
        ("Held for review", "A shared phone or email with a different surname is usually a household or a shared "
         "mailbox. A data steward decides. Until then the records stay apart."),
    ]),
    ("runbook", "Nightly load runbook", "agency", [
        ("Schedule", "Salesforce, HubSpot and Adobe files land at 02:00. Models run after the files arrive and "
         "audiences refresh by 05:00."),
        ("A replayed Adobe file", "Hits are keyed on hit id, so loading the same file twice adds nothing. Count "
         "the replayed rows in the reconciliation table and note them in the log."),
        ("Bad rows", "A hit with no visitor id, or with a time after the file arrived, is set aside with a reason. "
         "It is never dropped silently. Send the rows back to the web analytics owner."),
        ("A failed check", "If a check fails, keep yesterday's audiences and tell the client contact before 08:00."),
    ]),
    ("dictionary", "Data dictionary", "client", [
        ("loyalty_tier", "Seedling, Grower or Orchard, set by Salesforce. Empty means not a loyalty member."),
        ("email_opt_in", "True or false from HubSpot. Empty means the customer was never asked."),
        ("visitor_id", "The Adobe identifier of one browser. It is not a person until that browser signs in."),
    ]),
    ("access", "Access and masking", "client", [
        ("Roles", "Analysts see masked email and phone. Data stewards see full values so they can resolve "
         "matches. Masking is applied on the server, not in the screen."),
        ("Exports", "Audience exports leave only through the connected marketing tools, never as a file by email."),
    ]),
    ("estimate", "Internal estimate: phase two", "agency", [
        ("Effort", "Identity resolution for the store till system is estimated at three sprints, with one data "
         "engineer and half an analyst."),
        ("Risks", "The till exports have no stable customer id. Matching will lean on phone and loyalty card."),
    ]),
]

# (question, document id and section that answers it)
QUESTIONS = [
    ("Who is allowed to receive our emails?", "consent/Who may be emailed"),
    ("How fast do we have to act on an unsubscribe?", "consent/Timing"),
    ("Who should get the spring seed campaign?", "spring/Audience"),
    ("What is the media budget for March and April?", "spring/Goal and budget"),
    ("How will we measure lift on the seed campaign?", "spring/Holdout"),
    ("What counts as success for the workshop campaign?", "workshops/Success measure"),
    ("When are two records joined into one customer?", "matching/Joined automatically"),
    ("What happens when two people share a phone number?", "matching/Held for review"),
    ("What time do the source files arrive?", "runbook/Schedule"),
    ("The Adobe file was loaded twice, is that a problem?", "runbook/A replayed Adobe file"),
    ("What do we do with hits that have no visitor id?", "runbook/Bad rows"),
    ("A data check failed overnight, what now?", "runbook/A failed check"),
    ("What are the loyalty tiers?", "dictionary/loyalty_tier"),
    ("Does a visitor id identify a person?", "dictionary/visitor_id"),
    ("Who can see unmasked phone numbers?", "access/Roles"),
    ("Can I email an audience export to the client?", "access/Exports"),
]
