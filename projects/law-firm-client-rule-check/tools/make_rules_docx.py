"""Writes the made-up client's rules to the Word file the app reads."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clientrules import docx  # noqa: E402

H, N = "Heading1", "Normal"
RULES = [
    ("Title", "Security rules for outside law firms"),
    (N, "Issued by a maker of medical pumps to every law firm that works on its matters. Version of December 2026. "
        "This company and this document are made up for a demonstration."),
    (N, "We hand our outside law firms product designs, contracts, test records and personal data about our staff. "
        "We expect that information to be looked after as carefully as we look after it ourselves. These rules say "
        "what that means. Please answer each rule before new work starts: accept it, accept it with a wording you "
        "propose, or tell us by when you can accept it."),
    (H, "1. Words and order of precedence"),
    (N, "1.1 In these rules, \"Firm\" means the law firm and anyone working for it on our matters, including its "
        "subcontractors and suppliers."),
    (N, "1.2 \"Break-in\" means any access to, loss of or change to our information that we or the Firm did not "
        "allow, including a strong suspicion of one."),
    (N, "1.3 Where the annex and the numbered sections differ, the annex governs."),
    (H, "2. Break-ins"),
    (N, "We answer to hospitals and regulators for what happens to our information, so we need to hear of trouble early, while there is still time to act on it."),
    (N, "2.1 The Firm must tell us about a break-in within 48 hours of discovery by the Firm or anyone working "
        "for it."),
    (N, "2.2 The Firm must test its plan for handling a break-in at least once every 12 months."),
    (H, "3. Who may reach our information"),
    (N, "Most losses begin with an account that should not have been open. These rules are about the people behind the accounts, wherever they are employed."),
    (N, "3.1 Every person who can reach our information must sign in with a second factor. Emergency accounts "
        "kept for outages are allowed as an exception if they are named to us on request."),
    (N, "3.2 The Firm must check the background of every person before that person is given access to our "
        "information."),
    (N, "3.3 The Firm must train every person on information security at least once every 12 months."),
    (N, "3.4 The Firm must remove the access of a person who leaves within 24 hours."),
    (H, "4. Protecting our information"),
    (N, "These rules are about the machines and the copies. We do not prescribe a product; we look for the result and for proof of it."),
    (N, "4.1 The Firm must encrypt our information whenever it is sent over a network, using TLS 1.2 or later."),
    (N, "4.2 The Firm must encrypt our information where it is stored, using AES with 256 bit keys."),
    (N, "4.3 Laptops and phones that hold our information must be encrypted."),
    (N, "4.4 The Firm must store and handle our information only in the United States."),
    (N, "4.5 The Firm must install fixes for critical software flaws within 14 days."),
    (N, "4.6 The Firm must have its systems tested for weaknesses by an outside tester at least once every 12 "
        "months."),
    (N, "4.7 The Firm must keep records of who signed in and what they opened for at least 12 months."),
    (H, "5. Subcontractors and suppliers"),
    (N, "Your suppliers see our information too. We do not contract with them, so we look to you for their conduct as for your own."),
    (N, "5.1 The Firm must keep a list of the subcontractors and suppliers that handle our information and give it "
        "to us on request."),
    (N, "5.2 Each subcontractor and supplier must be bound in writing to keep our information confidential."),
    (N, "5.3 Anyone in the Firm who stores our documents must have an independent auditor's report on their "
        "security, covering a period that ended no more than 12 months ago."),
    (H, "6. New technology"),
    (N, "Tools that learn from what is typed into them are a special worry for a company whose value lies in unpublished designs."),
    (N, "6.1 The Firm must not put our papers into a generative AI tool without our written consent."),
    (H, "7. Return and destruction"),
    (N, "What no longer exists cannot be lost. We ask for the same care at the end of a matter as at its start."),
    (N, "7.1 When a matter ends, the Firm must delete all copies of our information within 30 days, backups "
        "included."),
    (H, "8. Good practice"),
    (N, "The two points below are listed for completeness. The first is a hope and the second applies only to some kinds of work."),
    (N, "8.1 The Firm should hold an ISO/IEC 27001 certificate."),
    (N, "8.2 Where the Firm handles patient health information for us, the Firm must sign a business associate "
        "agreement before the work starts."),
    (H, "Annex A. Short periods"),
    (N, "This annex repeats the short periods that matter most to us."),
    (N, "A.1 The Firm must tell us about a break-in within 24 hours of discovery by the Firm or anyone working "
        "for it."),
    (H, "How to answer"),
    (N, "Send one line for each rule. An accepted rule becomes a duty of the Firm for as long as it holds our "
        "information. Tell us at once if something you accepted stops being true, for example because you start "
        "to use a new supplier."),
]

if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "src/clientrules/data/client-rules.docx"
    target.write_bytes(docx.write(RULES))
