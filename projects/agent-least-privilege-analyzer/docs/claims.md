# Claims

- "Code writes the policy." | src/leastpriv/engine.py:1 | read propose(); live page diff
- "A short list of high-risk actions is refused whatever it says." | src/leastpriv/engine.py:11 | live step 3: iam:PassRole and iam:CreateAccessKey refused
- "A flagged tag blocks the model's keeps." | src/leastpriv/llm.py:91 | live step 3: nothing kept
- "Suspicious calls are left out of the baseline." | src/leastpriv/engine.py:44 | read baseline_events()
- "The replay has a limit." | src/leastpriv/engine.py:110 | read propose() and replay()
- "A failed model call is not trusted." | src/leastpriv/llm.py:27 | read chat() and review()
- "Permissions go from 14 to 5, and a past read of another customer's file is now denied." | src/leastpriv/engine.py:150 | live step 1: actions 14 → 5

## Not run
- Try it was run on the live page

## Pictures
- pending, added by the picture program
