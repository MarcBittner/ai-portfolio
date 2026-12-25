# Claims

- "Rules build the register and the verdict." | src/bsad/engine.py:29 | pytest 31 passed; live page
- "Most threats are triggered by declared facts about a service, and a few apply to all." | src/bsad/engine.py:32 | read threat_model()
- "Limit: the facts are written by hand, and no real system is read." | src/bsad/catalogue.py:1 | read the catalogue
- "A design is held on a critical finding or on three high ones." | src/bsad/design.py:185 | live page: first brief HOLD
- "Other findings give SHIP WITH CONDITIONS." | src/bsad/design.py:187 | live page: second brief
- "Limit: a fact set to "n/a" is skipped, so a brief marked "n/a" throughout reads SHIP." | src/bsad/design.py:165 | called review() with all n/a: SHIP, 0 checks
- "A decision needs a written note." | src/bsad/engine.py:126 | live page: empty note refused
- "Accepting a High or Critical risk also needs an approver name that is not the owning team's exact name, ignoring case and outer spaces." | src/bsad/engine.py:129 | live page step 3
- "Limit: the name and the evidence are typed text that nothing verifies." | src/bsad/engine.py:119 | read validate_decision(); "a" accepted as approver
- "Accepted risks stay in the exposure score." | src/bsad/engine.py:162 | accepted five risks: 479 before, 479 after
- "Limit: in Risk status they leave the open count, so accepting the five Critical risks turns Red into Amber." | src/bsad/engine.py:157 | called status_update(): Amber
- "A model figure of two or more ordinary digits is checked." | src/bsad/brief.py:28 | called valid() with "99": refused
- "If its digits are not among the facts, the rules note is shown." | src/bsad/brief.py:40 | read _ask()
- "Limit: single digits and words are not checked, and a sign, comma or leading point is ignored." | src/bsad/brief.py:28 | called valid() with 9 and a number word: accepted
- "Its register opens with 14 threats." | src/bsad/engine.py:29 | live page step 1
- "**Catalogue:** 6 services and 5 trust zones, 18 threats and 19 controls, with NIST 800-53, CIS v8, CSA CCM and ISO 27001 references." | src/bsad/catalogue.py:1 | counted the lists
- "**Rating:** likelihood times impact. A Critical gap is due in 30 days, High in 60, Medium in 90 and Low in 180." | src/bsad/engine.py:7 | read DUE_DAYS
- "**Design review:** 16 rules over the facts of a brief." | src/bsad/design.py:30 | counted CHECKS

## Not run

- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
