# CMMC Level 2: where do we stand, and what first?

**Live: https://cmmc-gap-order-desk.demo.tanglement.ai**

One page. In: which of the 110 requirements of NIST SP 800-171 revision 2 a company meets, and the date a contract needs
CMMC Level 2. Out: the score of 32 CFR 170.24, whether it is enough for a conditional certificate under 32 CFR 170.21,
and one person's order of work to that date. Mark an item as met or move the date and the result follows. A column says
which UK Cyber Essentials area the same evidence can also serve (our reading, not an official mapping).

The company, its 50 people, what it meets and every hour figure are made up. No language model is used. This is not an
audit or an assessment.

## Order of work

1. What may not be left open at the assessment: the security plan first, then most points, then fewest hours.
2. Of what may be left open, the fewest hours per point until the score is 88.
3. The rest, to be closed within 180 days.

Not modelled: "not applicable" requirements, DoD CIO variances, the time to book and run an assessment.

## Sources

- [32 CFR 170.24](https://www.law.cornell.edu/cfr/text/32/170.24), scoring
- [32 CFR 170.21](https://www.law.cornell.edu/cfr/text/32/170.21), what may stay open
- [DoD Assessment Methodology 1.2.1, Annex A](https://toolbox-piee.eb.mil/cms/sites/default/files/resources/2020-06/NIST%20SP%20800-171%20Assessment%20Methodology%20Version%201.2.1%20%206.24.2020.pdf), points per requirement; `scripts/build_table.py` makes the table from its text (`tests/sources/`)
- [NIST SP 800-171 r2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-171r2.pdf)
- [Cyber Essentials requirements v3.3](https://www.ncsc.gov.uk/files/cyber-essentials-requirements-for-it-infrastructure-v3-3.pdf)

## Run

`./run.sh setup && ./run.sh serve`, tests `./run.sh test`. Python 3.11, FastAPI, one static page, no database: each
visitor's changes stay in the browser.
