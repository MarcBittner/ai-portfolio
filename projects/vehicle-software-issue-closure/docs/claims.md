# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "A test run counts only on the build being released. Older runs stay visible and are marked, but do not close an issue. The latest run on the right build decides. The limit: a bench run counts as much as a run in the vehicle." | src/swquality/rules.py:29 | Browser: RUN-311 on 4.6.2 did not close the issue. A failing run on 4.7.0 after a passing one blocked it. Break attempt: a Bench run on 4.7.0 closed it
- "A refused closure lists what is missing. The server looks for a symptom, a way to reproduce it, an owner, a root cause, a corrective action, test limits, a passing run and passed regression checks." | src/swquality/rules.py:20 | Closure of CAL-117 and DIA-121 refused with three and five gaps. An issue emptied field by field listed each of the first six
- "S1 and S2 issues need a containment as well." | src/swquality/rules.py:11 | The emptied issue listed "No containment for a high severity issue" at S1 and S2, and not at S3 and S4
- "The limit: it sees that a root cause is written down, not that it is right." | src/swquality/rules.py:22 | The code tests root_cause for being non-empty only
- "Serious issues have to be fixed. S1 and S2 issues are refused as known limitations, and milder ones need a containment first. The limit: this relies on the severity being right. An S4 issue does not block the release, even with no owner." | src/swquality/rules.py:42 | PWT-104 refused with 409, DIA-121 refused for want of a containment. Browser: DIA-121 has no owner and is listed as not blocking
- "The verdict is worked out from the issues. There is no call to set it. The limit: runs and Mark passed are typed in by a person, and nobody signs them." | src/swquality/rules.py:46 | The routes in api.py were read: none sets the verdict. Browser: it moved from Hold to Release with known limitations
- "API: the routes are listed at /docs. A run has to give one value for each limit, and an issue holds up to 30 runs." | src/swquality/api.py:12 | Read in the code

## Not run

- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
