# Claims checked

- "The answer comes from the source files." | src/engine/org.js:23 | `npm test`; browser walk, local and live
- "Some sharing rules stop the check." | src/engine/metadata.js:47 | `npm test` refusal tests
- "The role hierarchy counts." | src/engine/access.js:44 | `npm test` hierarchy test; Try it step 5
- "The result leaves a record." | src/engine/evidence.js:6 | read; button present in the walk
- "A check request over 100 KB is refused." | src/server/server.js:24 | read; `npm test` server test
- "These block the release: a portal user gaining a case with personal data, a permission set newly adding View All on Case, Modify All on Case or View All Data, a looser org-wide default, and a changed Apex class where the check finds `FROM Case` with `without sharing` or with no sharing declaration that the check can read." | src/engine/release.js:45 | `npm test`
- "Seven people, one integration account and six cases in `org/data.json`." | org/data.json:2 | read

## Not run
- The Dockerfile: no Docker daemon.
- The download button was not pressed.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
