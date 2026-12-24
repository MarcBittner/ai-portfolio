# Claims checked for README.md

The app ran with no gateway, and again with a small fake gateway that returned replies written for the test. A browser script did the Try it steps on the first.

- "Code decides the verdict." | src/ReleaseGate.Api/Core.cs:68 | The fake gateway answered "PASS" for the blocked AI draft case. The page still showed BLOCK.
- "Missing facts stop the decision." | src/ReleaseGate.Api/Core.cs:68 | Sent only a failing phi_log_findings: needs-info. Sent text in security_signoff: block.
- "Model citations are checked." | src/ReleaseGate.Api/Core.cs:98 | Replies citing R99 and citing no rule were marked rejected and still shown. "PASS: all fine [R11]" was marked verified.
- "It works without a model." | src/ReleaseGate.Api/Core.cs:74 | Ran each guided case with no gateway. The checkbox was disabled.
- "The model is called afterwards, and only to explain a block or a review." | src/ReleaseGate.Api/Explain.cs:44 | Asked for a model explanation of a pass and a needs-info case: the gateway log shows no request for them.
- "The verdict is NEEDS-INFO, and three rules have no fact to check." | src/ReleaseGate.Api/spec.json:20 | Read in the page: R8, R10 and R15.
- "The gate's verdict is compared with the expected one for 18 cases." | src/ReleaseGate.Api/Evaluate.cs:15 | Counted the cases in spec.json. The eval showed 18 rows, all ok.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- A real model: no gateway was available, so only the fake one answered.
- The Docker build: no image was built.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- Whether the live demo has a gateway set could not be seen from here.
- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
