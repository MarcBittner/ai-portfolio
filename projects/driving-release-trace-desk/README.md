# driving-release-trace-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://driving-release-trace-desk-demo.tanglement.dev

![release blocked with open findings and traceability measures](docs/screenshot.png)

An engineering quality team has to show that a new release of automated truck software is complete before it is frozen: every requirement leads to design, code and a passing test, changes have been followed through, and each problem found has been dealt with. This desk runs that check, says what blocks the release and builds the evidence for an audit. All vehicles, records and people are invented, and it is not a safety assessment.

## Try it

1. **Highway braking 4.2** is loaded and reads **Blocked, 7 open findings**.
2. In the traceability table, select **SWR-20**. You see what it traces up to and down to, and that **SYS-20** above it is at revision 2.
3. Press **Update SWR-20 and confirm the link**, fill in **Root cause** and **Corrective action**, and press **Close and verify**. Its design and test case now show as new findings, because the change carries down.
4. Press **Lane keeping 2.7.1**, which is **Ready to baseline**. Under **Change impact**, choose **SYS-60** and press **Raise change**. The release is blocked and the impacted records are listed.
5. Press **Build audit evidence packet** for the measures, the traceability table, findings and changes.

## Why it is built this way

- Each link records which revision it was checked against, so a changed requirement makes the links below it suspect without anyone flagging them.
- A finding closes only with a root cause and a corrective action, and the checks run again to confirm the gap is gone.
- A baseline ID is issued only with no open findings. It is derived from the build and every record revision.
- The rules are plain code, so the same records always give the same findings.

## Technical details

- Python 3.11, FastAPI and one static page. `src/tracedesk/rules.py` holds the trace graph, checks, measures and evidence packet; `data.py` the invented records.
- The service keeps no state: the page sends your actions and they are replayed on a copy of the records, so visitors do not affect each other.
- Findings name Automotive SPICE process areas as a guide. The checks cover a small part of them and of ISO 26262.
- Tests cover that the planted gaps are found and nothing else, tracing in both directions, change impact, the baseline rule and the API.
- Not included: import from a requirements or test tool, stored records, sign-in, signatures. Recording a fix marks the record fixed; it does not run code or tests.

```sh
docker build -t driving-release-trace-desk . && docker run -p 8080:8080 driving-release-trace-desk
```
