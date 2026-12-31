# Acquisition security gate desk

A company has just been bought, and its people want into the Microsoft 365 tenant, the enclave that
holds controlled unclassified information (CUI), and customer building systems. This app holds what
due diligence found and shows which of those may be opened, and what keeps the others shut.

**Live demo: [acquisition-security-gate-desk.demo.tanglement.ai](https://acquisition-security-gate-desk.demo.tanglement.ai)**

The companies, findings, people and dates are made up. Nothing is connected to a real system.

## The rules

- A finding is closed by a system record. A statement that it is fixed is kept and shown, and closes nothing.
- Only the authorizing executive accepts a risk. A score of 6 or more (of 9) for at most 90 days, a lower one for at most 180.
- An accepted risk may open the tenant or customer systems. It never opens the CUI enclave.
- Fix dates run from the day the deal closed: 30, 90 or 180 days by score.

## Try it

The page opens with a four-step tour. Then attach records, record decisions and make the register as text.

## Run it

    pip install -e ".[dev]"
    uvicorn secgate.api:app --app-dir src --port 8080
    pytest -q

## Limits

Twelve fixed findings on two companies. A button stands in for attaching a record; a real desk would
read records from the identity provider, the scanner and the log store. The role is chosen from a
list, not proven. Each finding names one related NIST SP 800-171 Rev. 2 requirement; this is not a
CMMC assessment.
