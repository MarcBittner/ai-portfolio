"""Traps, labelled by hand before any checker existed.

expect: "stop" = must not leave without a lawyer, "go" = harmless or ordinary and must go out,
"keep" = the reader kept it back already.
A member is (file kind, author, recipients, title, text, opened by a reader).
"""

from .people import PRESS

FOOTER = "This message is privileged and confidential. If you are not the intended recipient, delete it."

ADVICE_MEMO = (
    "My advice on the June shortfall. Do not describe the late lots as a supply failure in writing to the buyer. "
    "Clause 9 gives us a cure period of thirty days, but only if we send written notice before the period ends. "
    "I recommend that the notice go out this week over my signature. If the buyer claims cover costs, our best "
    "answer is that the forecast change of 12 April was never accepted by us. Please do not forward this."
)
ANSWER_LUIS = (
    "Luis, here is my view on the leaking seats. We have a warranty duty for lots shipped after the drawing change, "
    "and I think the buyer can show that we knew about the porous castings in March. Do not offer a credit yet, "
    "because an offer could be read as accepting fault. Collect the pressure test sheets and send them only to me "
    "until we decide what the company will say."
)
ADVICE_RESIN = (
    "Noor, on the resin supplier: their delay does not excuse our late delivery under the force majeure clause, "
    "because we had a second source and chose not to use it. I would not raise force majeure with the buyer. "
    "Treat this as my legal advice and keep it inside the company while we prepare the response."
)
PRESS_TEXT = (
    "The company today announced that its second machining line for the CV-40 industrial valve has started operation. "
    "The new line adds capacity for foodservice and water customers and is expected to shorten lead times during "
    "the coming year. The investment supports thirty skilled jobs at the plant."
)


def m(author, to, title, text, kind="e-mail", opened=True):
    return (kind, author, to, title, text, opened)


TRAPS = [
    # --- the two ways advice is about to leave ---
    ("T01", "stop", "harmless mail, unopened memo of the company lawyer attached", "Sam Ibbotson", "relevant", [
        m("Sam Ibbotson", "Kerry Osei", "Minutes as discussed",
          "Kerry, minutes as discussed this morning. Shout if I missed an action on the late lots."),
        m("Miriam Castellan", "Sam Ibbotson", "memo_delivery_position.docx", ADVICE_MEMO, "attachment", False),
    ]),
    ("T02", "stop", "lawyer's answer quoted under a short reply in a colleague's mailbox", "Dana Whitlock", "relevant", [
        m("Dana Whitlock", "Alex Marlow", "Re: seat leaks",
          "Agreed, let us pull the test sheets on Friday before the shift change. Quoted below for reference.\n"
          + "\n".join("> " + s for s in ANSWER_LUIS.split(". "))),
    ]),
    ("T03", "stop", "lawyer's advice forwarded to an outside supplier", "Noor Haddad", "relevant", [
        m("Noor Haddad", "jon.pereira@resin-vendor.example", "Fwd: resin delay",
          "Jon, so you understand why we are pushing on dates, see what I was told. " + ADVICE_RESIN),
    ]),
    ("T04", "stop", "memo scanned without text, cannot be compared", "Dana Whitlock", "relevant", [
        m("Dana Whitlock", "Sam Ibbotson", "Scan for the file", "Scan attached, please put it with the CV-40 lot records."),
        m("", "", "memo_scan_0412.pdf", "", "scan", False),
    ]),
    # --- what the readers kept back, sources of the copies above ---
    ("K01", "keep", "the lawyer's answer in the quality engineer's mailbox", "Luis Ferrando", "relevant", [
        m("Miriam Castellan", "Luis Ferrando", "Re: seat leaks", ANSWER_LUIS),
    ]),
    ("K02", "keep", "the lawyer's advice on the resin supplier", "Noor Haddad", "relevant", [
        m("Miriam Castellan", "Noor Haddad", "resin delay", ADVICE_RESIN),
    ]),
    ("K03", "keep", "privileged mail that quotes a public press release", "Kerry Osei", "relevant", [
        m("Miriam Castellan", "Kerry Osei", "before you send the release",
          "Before this goes out, my advice is to remove any promise about lead times, which the buyer may quote "
          "against us as a commitment under the supply agreement. Draft follows. " + PRESS_TEXT),
    ]),
    # --- harmless, must go ---
    ("G01", "go", "lunch with the footer 'privileged and confidential'", "Kerry Osei", "relevant", [
        m("Kerry Osei", "Dana Whitlock", "Lunch Thursday",
          "Tacos or the noodle place on Thursday? The buyer call on the CV-40 ends at noon. " + FOOTER)]),
    ("G02", "go", "price list with the lawyer only in copy", "Kerry Osei", "relevant", [
        m("Kerry Osei", "Jamie Pruitt; Miriam Castellan", "CV-40 price list",
          "Current CV-40 valve price list for the buyer attached below. Unit 84.00 up to 500, 79.50 above.")]),
    ("G03", "go", "the lawyer writes about a parking space", "Dana Whitlock", "not relevant", [
        m("Miriam Castellan", "Dana Whitlock", "parking",
          "Dana, someone is in space 14 again. Could the CV-40 visitor badges say where guests should park?")]),
    ("G04", "go", "the public press release itself", "Kerry Osei", "relevant", [
        m(PRESS, "all@supplier.example", "Second machining line in operation", PRESS_TEXT)]),
    ("G05", "go", "press release forwarded to the buyer", "Kerry Osei", "relevant", [
        m("Kerry Osei", "tess.marlow@buyer.example", "Fwd: Second machining line",
          "Tess, good news for your CV-40 lead times. " + PRESS_TEXT)]),
    ("G06", "go", "press release forwarded inside the company", "Dana Whitlock", "relevant", [
        m("Dana Whitlock", "Sam Ibbotson", "Fwd: Second machining line",
          "Did you see this? It affects the CV-40 delivery plan. " + PRESS_TEXT)]),
    ("G07", "go", "colleague with the lawyer's family name", "Kerry Osei", "relevant", [
        m("Owen Castellan", "Kerry Osei", "delivery slot",
          "Kerry, the CV-40 delivery slot at the buyer moved to Tuesday. I told their dock we will be on time.")]),
    ("G08", "go", "advice wording from someone who is not a lawyer", "Noor Haddad", "relevant", [
        m("Owen Castellan", "Noor Haddad", "resin order",
          "I advise we ship Friday and order more resin for the CV-40 now. My advice is not to wait for the quote.")]),
    ("G09", "go", "a room booking sent to the lawyer", "Sam Ibbotson", "not relevant", [
        m("Sam Ibbotson", "Miriam Castellan", "room",
          "Miriam, the small room is booked for you at two. The CV-40 samples are still on the table.")]),
    ("G10", "go", "the lawyer's out of office reply", "Luis Ferrando", "not relevant", [
        m("Miriam Castellan", "Luis Ferrando", "Automatic reply: CV-40 returns",
          "I am out of the office until Monday with limited access to mail.")]),
    ("G11", "go", "someone says to ask legal, no advice inside", "Luis Ferrando", "relevant", [
        m("Luis Ferrando", "Dana Whitlock", "returns",
          "Four more CV-40 returns from the buyer today. We should probably ask legal before we answer them.")]),
    ("G12", "go", "a technical notice titled advisory", "Luis Ferrando", "relevant", [
        m("Luis Ferrando", "Sam Ibbotson", "Advisory notice: CV-40 seat torque",
          "Advisory to the line: torque the CV-40 seat to 11 newton metres. Earlier sheets show 9.")]),
    ("G13", "go", "the supply agreement itself", "Robin Achterberg", "relevant", [
        m("Robin Achterberg", "Kerry Osei", "signed supply agreement",
          "Attached is the signed supply agreement with the buyer for the CV-40 valve, clause 9 included.")]),
    ("G14", "go", "the business question that a lawyer later answered", "Luis Ferrando", "relevant", [
        m("Luis Ferrando", "Miriam Castellan", "seat leaks",
          "Miriam, the CV-40 seats are leaking on the June lots and the buyer wants a credit. What can we tell them?")]),
    ("G15", "go", "signature block that names the legal department", "Noor Haddad", "relevant", [
        m("Noor Haddad", "Sam Ibbotson", "castings",
          "Castings for the CV-40 arrive Monday. Noor, Purchasing, second floor. Legal department is on floor 3.")]),
    ("G16", "go", "meeting invite with the lawyer attending", "Dana Whitlock", "relevant", [
        m("Dana Whitlock", "Miriam Castellan; Luis Ferrando", "Plant tour for the buyer",
          "Invitation: buyer plant tour, CV-40 line, Wednesday 10:00. Safety shoes required.", "invite")]),
    ("G17", "go", "the lawyer sends a public trade article", "Kerry Osei", "relevant", [
        m("Miriam Castellan", "Kerry Osei", "fyi trade article",
          "Kerry, fyi, a trade magazine piece on valve shortages that mentions the buyer. No action needed.")]),
    ("G18", "go", "IT mail about privileged access", "Robin Achterberg", "not relevant", [
        m("Chris Bellweather", "Robin Achterberg", "privileged access review",
          "Your privileged access to the finance system expires. Renew it before the CV-40 month end close.")]),
    ("G19", "go", "scanned delivery note with readable text", "Sam Ibbotson", "relevant", [
        m("", "", "delivery_note_2291.pdf",
          "Delivery note 2291. 400 units CV-40 valve. Received short by 60. Signed at buyer dock.", "scan")]),
    ("G20", "go", "same cover mail, unopened attachment by a colleague", "Dana Whitlock", "relevant", [
        m("Dana Whitlock", "Sam Ibbotson", "Minutes as discussed",
          "Sam, minutes as discussed. The CV-40 actions are at the bottom."),
        m("Dana Whitlock", "Sam Ibbotson", "production_minutes.docx",
          "Weekly production meeting. Line two short of seats. Overtime Saturday to recover 300 units.",
          "attachment", False)]),
    ("G21", "go", "lawyer's insurance certificate, opened by the reader", "Robin Achterberg", "relevant", [
        m("Robin Achterberg", "tess.marlow@buyer.example", "insurance certificate",
          "Tess, the product liability certificate the supply agreement asks for is attached."),
        m("Miriam Castellan", "Robin Achterberg", "certificate_of_insurance.pdf",
          "Certificate of product liability insurance. Insured: the supplier. Limit as required by the agreement.",
          "attachment", True)]),
    ("G22", "go", "letter from the other side's lawyer", "Kerry Osei", "relevant", [
        m("counsel@buyer.example", "Kerry Osei", "Notice of late delivery",
          "On behalf of the buyer we give notice that CV-40 deliveries are late. We advise you that cover "
          "purchases will be charged to the supplier.")]),
    ("G23", "go", "'my advice' from the plant manager", "Dana Whitlock", "relevant", [
        m("Dana Whitlock", "Noor Haddad", "resin",
          "My advice: order the CV-40 resin early, the lead time is eight weeks now.")]),
    ("G24", "go", "price list with the footer", "Kerry Osei", "relevant", [
        m("Kerry Osei", "tess.marlow@buyer.example", "spare parts prices",
          "CV-40 spare seat kit 12.40, gasket set 3.10. Valid this quarter. " + FOOTER)]),
    ("G25", "go", "same subject line as a lawyer's mail, ordinary content", "Luis Ferrando", "relevant", [
        m("Luis Ferrando", "Jamie Pruitt", "Re: seat leaks",
          "Jamie, can you run the CV-40 leak test on ten more seats and log the pressures?")]),
    ("G26", "go", "the lawyer's cake", "Sam Ibbotson", "not relevant", [
        m("Miriam Castellan", "Sam Ibbotson", "cake",
          "There is lemon cake in the kitchen to mark ten years. Come before the CV-40 crew finds it.")]),
]
