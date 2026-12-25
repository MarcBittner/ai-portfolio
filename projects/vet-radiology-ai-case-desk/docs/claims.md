# Claims, for the reviewer

- "**Code picks the step, the model writes the message.**" | src/vetrad/resolver.py:46 | live: each worked study showed the rule's step; "struggling to breathe" is not in NOTE_FLAGS
- "**A model draft is checked before use.**" | src/vetrad/drafts.py:45 | live: the overconfident message was blocked; eval drafts 3/3 allowed, 8/8 blocked
- "**A clinician approves.**" | src/vetrad/service.py:94 | read approve(): drafts.check runs on the sent message
- "**A study is actioned once.**" | src/vetrad/service.py:100 | read the conditional update; 27 tests pass
- "Image quality under 60: repeat the views." | src/vetrad/resolver.py:8 | live VR-4105
- "Publishing early is refused until a reason is written." | src/vetrad/service.py:11 | live: "publishing early needs a written reason (10+ characters)"

## Not run
- The Docker image was not built. npm run dev was not used.

## Pictures
- pending

## Unsure
- none
