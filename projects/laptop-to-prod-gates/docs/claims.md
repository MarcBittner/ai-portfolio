# Claims checked

- "Passing and failing come from the rules, and the model words the result afterwards." | src/promogates/api.py:64 | read explain: it takes a finished result; "Ask the model" left the verdict unchanged
- "A reply over 700 characters is dropped, and so are many replies with a number or file name that the findings lack." | src/promogates/llm.py:32 | test_model_reply_must_stay_inside_the_findings passed
- "A check for `prod` also reads the dev and staging settings." | src/promogates/engine.py:210 | "moving tag" breakage on staging fails a prod check
- "The command line and the web page call it, and the verdict id is a hash of the target and the results." | src/promogates/engine.py:222 | test_cli_gives_the_same_verdict_as_the_library passed
- "The page opens on **Visit scheduler API (works on my machine)**, where five of eight checks fail." | src/promogates/samples.py:36 | page showed "BLOCKED: 5 of 8 gates fail"
- "Three of the failures belong to production and disappear." | src/promogates/samples.py:36 | switched to staging: "2 of 8 gates fail"

## Not run

- Try it on the live address: the network of this session refuses the host. The steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
