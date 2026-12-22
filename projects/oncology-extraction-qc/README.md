# oncology-extraction-qc

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://oncology-extraction-qc-demo.tanglement.dev

![accuracy by field, the discrepancy list and the source page with the value highlighted](docs/screenshot.png)

Software can read a pile of pathology reports and oncology notes and pull out the diagnosis, stage and biomarkers. Someone has to decide whether that output is good enough to hand to a client. This desk is for that person: it measures each field, shows the source page behind every mistake, warns when quality slips and writes the validation report. All patients and records are invented.

## Try it

1. Press **Reset demo**. The December batch reads **HOLD**, and **Accuracy by field** marks the weak figures in red.
2. In the table under **Discrepancies to resolve before release**, select patient **P-12009**, field **HER2 status**. The extractor said Positive. The highlighted line says 2+ with FISH not amplified, which is negative.
3. Press **Extractor wrong: use the reference value**, then **Withhold all open critical values**. The batch reads **RELEASE**, and **Download CSV** and **Open FHIR bundle** unlock.
4. Press **Compare candidate with current**. The candidate fixes many values, but the screen says **Do not ship yet** and lists the stage values it broke.
5. Press **Write client report**. It gives accuracy with 95% intervals, the drift against July to September and the limitations.

## Why it is built this way

- Every extracted value carries its document, page and character position. A reviewer can check a figure in seconds instead of rereading a chart.
- A batch is held while any diagnosis, stage or biomarker discrepancy is unreviewed. A withheld value is left out of the exports and counted in the report.
- Missed values and wrong values are counted separately. A field can be 92% accurate on what it found and still miss four stages in ten.
- A candidate fix is compared value by value. A better average can hide values that were right before and are wrong now.

## Technical details

- Python 3.11 and FastAPI (`/docs`). Counts for recall, precision and accuracy are SQL over an in-memory SQLite table. Intervals are Wilson 95%.
- The extractor under test is a small set of text rules with planted weaknesses, standing in for a model. The same checks work on any extractor that reports a value and its source position.
- The records come from a seeded generator, which also provides the reference values. A faxed source with different wording appears in November, which causes the drift.
- One static HTML page, no build step. One Docker image. Reviews are kept in memory, reset on restart and shared by all visitors.
- The FHIR export is a plain Observation bundle with text codes. It has not been checked against a FHIR profile and uses no SNOMED or LOINC codes.
- Tests (pytest, run in CI) cover source positions, the SQL counts, the drift alarm, the release gate, the review decisions and the exports.
- Not included: sign-in, a second reader, agreement scores, PDF or image input.

```sh
docker build -t oncology-extraction-qc . && docker run -p 8080:8080 oncology-extraction-qc
```
