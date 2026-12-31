# Can this update of medical record software ship?

US medical record software is certified against federal rules. A release can break that. This page takes one
made-up update with 8 changes and answers **ship** or **stop**: for each change the rule it touches, the rule's
own words with its link, and what has to be there first.

The software, the changes and the results are made up. Which change touches which rule is a table written by hand
(`src/certgate/release.py`): our reading, not legal advice.

**Live demo: [record-cert-gate.demo.tanglement.ai](https://record-cert-gate.demo.tanglement.ai)**

## Try it

1. Press **Check this update**. It answers STOP: change 2 has no third-party audit.
2. Tick the missing audit, or untick **In this update** on change 2. It answers SHIP.
3. Untick any attached result and it stops again.

## The rules

45 CFR 170.315(b)(10) and (d)(2), 170.404(a)(2)(i), 170.405(b)(8), 170.523(m)(2), and 21 CFR 1311.300(a)(2).
The section texts read at eCFR on 2026-12-31 (in force from 2026-12-28) are in `src/certgate/rules/`; a test
checks every quote on the page against them. Only these six are checked.

## Run it

    pip install -e '.[dev]' && pytest
    uvicorn certgate.api:app --app-dir src --port 8080
