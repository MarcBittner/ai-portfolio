# FHIR release check desk

Before a new build of a patient-data API ships, somebody has to say yes or no. This app runs 13 checks
against a build (functional, regression, integration, performance and security), gives a go or no-go,
and writes each failure up as a defect with the requests that show it.

The patients, results and builds are made up. The server under test is a small FHIR R4 simulator, not a
certified FHIR server.

**Live demo: [fhir-release-check-desk.demo.tanglement.ai](https://fhir-release-check-desk.demo.tanglement.ai)**

## Try it

1. Press **Run release checks** on candidate 1. Open a red line to read the defect report.
2. Pick candidate 2 and run again. The page says what was fixed and what broke.
3. Press **Test the tests**: each defect is planted alone and the checks that catch it are listed.
4. Write your own check: a request, a field and the value it must have.

## In a pipeline

`src/releasedesk/checks.py` is the suite and its command line in one file, standard library only:

    python release_checks.py https://fhir-release-check-desk.demo.tanglement.ai/fhir/4.2-rc1 --junit results.xml

It exits 1 on a no-go. The demo token is `demo-token`. Over the network the time budget is 1000 ms per
search (`--budget-ms`); the page uses 250 ms.

## Files

- `server.py`: the simulator and the defects that can be switched on.
- `checks.py`: the checks, the verdict, the defect report, JUnit XML and the HTTP runner.
- `api.py`: the web app. On the page the checks call the simulator inside the same process.

## Run

    pip install -e ".[dev]"
    uvicorn releasedesk.api:app --port 8080
    pytest && ruff check .
