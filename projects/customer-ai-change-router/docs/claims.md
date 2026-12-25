# Claims

- "The route comes from short rules." | src/change_router/engine.py:11 | read route(); posted core true with count 2 and 4, got extension then upstream
- "A core change wanted by at least 3 other customers goes upstream; other core changes get a hook." | src/change_router/engine.py:13 | same, and the live page
- "Model and identifier changes add a blocking check." | src/change_router/engine.py:23 | pressed the vpc-endpoint sample on the live page
- "The executive brief is checked for plain language." | src/change_router/engine.py:65 | python -m change_router.evaluate: plain executive briefs 8/8; tests/test_engine.py readability test passed
- "No sentence may pass 22 words, and 15 listed technical terms count as a failure." | src/change_router/data.py:37 | counted JARGON: 15
- "The samples have expected routes." | src/change_router/evaluate.py:14 | python -m change_router.evaluate: router 8/8, everything-into-core 2/8
- "The router matches 8 of 8, while sending everything to the shared product matches 2 of 8." | src/change_router/evaluate.py:14 | same command

## Not run

- Nothing in Run it: the four commands were run in a copy of the folder.
- Try it was walked on the second host name of the live demo (customer-ai-change-router.demo.tanglement.ai). On the machine used, the address in the README answered curl but timed out in headless Chromium, as did the other "-demo" hosts.

## Pictures

- Pending.

## Unsure

- Nothing listed.
