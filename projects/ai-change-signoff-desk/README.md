# AI change sign-off desk

A small release gate for software written with AI help in a regulated laboratory product. Made-up data; not a validated system, and no claim of compliance with 21 CFR Part 11 or GxP.

**Live:** https://ai-change-signoff-desk.demo.tanglement.ai

## What you can do
- Close the open gates on a change: requirement link, approved AI tool, session record, a test that failed on the old code, a reviewer who is not the author.
- Sign with a PIN. The signature holds only for the version signed.
- Alter an audit entry and watch the record block itself (each entry is sealed with an HMAC over the one before it).
- Compare three product lines before and after AI-assisted work; a speed gain with more escaped defects does not count.

## Run
    PYTHONPATH=src python3 -m signoff   # http://localhost:8080
    pytest

Python 3.11 standard library and plain JavaScript. The server keeps no state: the record is rebuilt from the sealed trail the page holds.
The demo sealing key and PIN are in the source on purpose; a real system keeps keys in a vault and checks who the signer is.
