"""The three prepared wordings of the instruction. Each is the one before plus something."""

_FIRST = (
    "Review the mails of Brenmoor Pumps for the lawsuit brought by the City of Port Ellery. "
    "The city says the VX-400 vertical turbine pumps it bought failed, and asks what Brenmoor "
    "knew about this and when. Mark a mail as relevant if it matters to that question: faults, "
    "failures, tests or complaints about the VX-400 pumps, what anyone at Brenmoor knew, said or "
    "decided about them, and the city's complaints. Do not mark routine orders, marketing, office "
    "matters or other products. Separately, mark a mail as legal advice if it gives, asks for or "
    "passes on advice from a lawyer that may be kept back."
)
_EXPLAINED = (
    ' "Heron" is the in-house code name of the VX-400. "The Tuesday thing" is the pressure test '
    "of the VX-400 that failed. Key people: Dana Okafor, chief engineer; Piet Vermeer, head of "
    "the test lab; Sam Reyes, quality manager; Ines Marr, the company's lawyer; Tom Halloran, "
    "account lead for Port Ellery."
)
_DOUBT = " When in doubt, mark it as relevant."

WORDINGS = {
    "first": {"name": "as first written", "version": "1", "parts": [_FIRST]},
    "explained": {"name": "with the code name and people explained", "version": "2",
                  "parts": [_FIRST, _EXPLAINED]},
    "doubt": {"name": "when in doubt, mark it", "version": "3",
              "parts": [_FIRST, _EXPLAINED, _DOUBT]},
}


def text(key):
    return "".join(WORDINGS[key]["parts"])
