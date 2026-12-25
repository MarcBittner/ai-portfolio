# Claims

- "The release number is compared with the changes found." | src/edgevoice/apisurface.py:84 | pressed Check API compatibility on the codec release: blocked, needs major
- "A removed function, parameter or field, or a changed return, parameter or field type, needs a major release, and removing a function or stream not deprecated earlier is blocked." | src/edgevoice/apisurface.py:92 | read diff; tests for the four proposals passed
- "The limit: the deprecation rule covers only functions and streams, and some changes, such as the order of parameters or a function turned into a stream, are not compared." | src/edgevoice/apisurface.py:92 | diffed copies of 1.4.0: reversed parameters gave no change; a removed type passed as 2.0.0
- "The check verifies an Ed25519 signature, then the device, the clock and the expiry day." | src/edgevoice/trust.py:52 | read check_license
- "A failed wave holds the later waves." | src/edgevoice/fleet.py:65 | tampered and rogue rollouts: failed 3, held 9
- "The limit: the failing wave is tried in full, and an older version is refused without stopping the rollout." | src/edgevoice/fleet.py:65 | old rollout: failed 12, held 0
- "A build is compared with a second build by hash." | src/edgevoice/packaging.py:71 | pressed both build buttons
- "The limit: the package holds generated stand-in files, not compiled code, and the unpinned step adds one fixed file to stand for a time stamp." | src/edgevoice/packaging.py:56 | read build; second package had 7 files against 6
- "Releases: there are four proposed releases, written into apisurface.py." | src/edgevoice/apisurface.py:160 | read CANDIDATES
- "Compares a proposed release with 1.4.0, and runs a list of up to 40 stream calls through a state machine" | src/edgevoice/apisurface.py:175 | pressed Check and Misuse it
- "Builds a package for one of four targets twice, lists its components and picks a backend" | src/edgevoice/packaging.py:77 | pressed the buttons on Packages
- "Issues a signed license and checks it under five situations" | src/edgevoice/trust.py:52 | pressed all five buttons
- "A license is signed and names a device." | src/edgevoice/trust.py:36 | ran the license cases
- "A change to the signed details, or a check on a device the license does not name, is refused." | src/edgevoice/trust.py:66 | ran the license cases on the page
- "The limit: the demo takes the highest day seen from the request, and a device id containing | is cut there." | src/edgevoice/trust.py:48 | read the request code; a second reader ran HH-001|x

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local `./run.sh serve`.
- The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
