# Which tests still count?

A green test result proves something about the code it ran on, and that code may have changed since.
This app takes one release of device software with its old test results and answers: can it go out,
what is missing, and who does the next step.

**Live demo: [which-tests-still-count.demo.tanglement.ai](https://which-tests-still-count.demo.tanglement.ai)**

The device (a bedside fluid warmer), the people, the dates and every temperature and time are made up.
This is not a medical product and no advice on one. The C code runs on an ordinary computer with
simulated sensors, not on a device.

AI-Assisted. Created by a professional software engineer with AI assistance.

## Try it

1. Press **Check this release**. The answer is "No. 2 of 16 are not proven.", worst harm first. **Show why** has the lines of code.
2. Choose the corrected comment and check. Nothing is missing: a comment changes no compiled code.
3. Choose the changed shared number and check. Some green results no longer count and others stay.

**Tour, 3 steps** does the same walk. **All 16 requirements** lists each one with its tests.
**How far to trust this** holds the check against 24 practice changes.

## How it decides

Every test run writes down, for itself: the build it ran on, a fingerprint of each function it executed
(from gcov), of the test's own compiled code, of the requirement's text, and the compiler version and
options. A result counts when it passed and all of that is the same in the release being checked.
A test of the whole device remembers the whole program.

A function's fingerprint is made from its machine code, what it points to, and the constant data behind
that, read from the object files. So an edited comment changes nothing, and a number in a shared header
changes each function that uses it. Lines that are new since version 2.3 and that no counting result has
run are listed as untested. Anything the tool cannot read means every test runs again.

The price: the release is built with inlining, cloning and merging of functions turned off
(`firmware/options.txt`), so that a function in the coverage run is the same function as in the release.
The program is somewhat slower and larger than a fully optimized one. A renamed function counts as new.

No AI model is used to decide or to word anything, and none is needed.

## Checked against

`data/practice.csv` holds 24 small patches on the finished release. For each one the outdated results were
written down in `data/hand_list.csv`, from the lines each test runs, before the checker existed. The
checker never opens that file. All 20 tests are then really run on each patched version. The page shows,
apart: outdated results still counted, good results sent back for nothing (this tool compares whole
functions, so it has some), the tests to run again compared with running everything, and any failed test
that had not been called outdated.

## Limits

Choosing tests this way helps to plan testing and to find gaps. Teams in this trade still run the whole
set before a release goes out. Comparing code does not see timing on real hardware. Requirements and
changes are plain CSV files with ids; nothing is connected to a requirements or ticket tool.

## Who works this way

- [General Principles of Software Validation](https://www.fda.gov/media/73141/download), 4.7: a small local change can have a wide effect; analyze it, then run regression tests.
- [Content of premarket submissions for device software](https://www.fda.gov/media/153781/download): hazards traced to requirements, design and tests with their results.
- [21 CFR 820.10](https://www.law.cornell.edu/cfr/text/21/820.10): the rule points to ISO 13485, including design and development, clause 7.3.
- [IEC 62304 on the list of recognized standards](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfStandards/detail.cfm?standard__identification_no=38829).
- [Azure Pipelines Test Impact Analysis](https://learn.microsoft.com/en-us/azure/devops/pipelines/test/test-impact-analysis): runs the tests a change touches, and all of them when it cannot tell.
- [testmon](https://testmon.org/): the same idea for pytest.
- GCC: [one section per function](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html), [gcov JSON output](https://gcc.gnu.org/onlinedocs/gcc/Invoking-Gcov.html).
- [Zephyr safety overview](https://docs.zephyrproject.org/latest/safety/safety_overview.html): requirements tracing and test coverage in an open operating system for small devices.

## Run it

```
docker build -t which-tests . && docker run --rm -p 8080:8080 which-tests
docker build --target test -t which-tests-test . && docker run --rm which-tests-test
```

The first build stage compiles the C code, runs the tests under gcov and builds the 24 patched versions.
The hosted image holds the object files, the run records and Python, and no compiler. At every press the
server reads those files and decides anew.

With gcc and `patch` installed: `pip install -e ".[dev]"`, `python -m stillcounts.build --out built`,
`uvicorn --factory stillcounts.app:create_app`, `pytest`.
