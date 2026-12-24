# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "The table and the preview use the same rule." | lib/release.ts:52 | read both callers; changed an entry and saw table and preview change together
- "`mapEntry` turns an entry into what the component will receive, and both read its answer." | components/Desk.tsx:11 | read both callers
- "It looks at fields, not at the drawn page, so a layout or color fault gets past it." | lib/release.ts:52 | read the function: it returns fields and errors only
- "An adapter turns a breaking change into a minor one." | lib/release.ts:97 | `npm test`, 9 tests passed; ticked two adapters: 2.5.0
- "Old content keeps working and the release notes mark the old way as deprecated." | lib/release.ts:113 | read the release notes after ticking the adapters
- "It needs something to work from: clear the heading of the portal entry and the picture adapter has no text to use, so the release is blocked again." | lib/release.ts:79 | cleared the heading with the adapter on: blocked
- "Content can be the fix too." | components/Desk.tsx:32 | changed the tone of the banner: safe again
- "Editing an entry reruns the check at once." | components/Desk.tsx:28 | changed the tone of the banner: safe again
- "The edit lives in the browser tab and is gone after a reload." | components/Desk.tsx:25 | reloaded the page: sample content is back
- "A build pipeline can ask the same question." | app/api/release/route.ts:7 | `npm test`, 9 tests passed; posted a release with curl
- "A `POST` to `/api/release` runs the same check and answers with the verdict, and an unknown change is refused." | lib/release.ts:134 | posted a known change: 200 and blocked; an unknown change: 422
- "It checks the sample entries on the server, not the edits made in a browser." | app/api/release/route.ts:7 | read the route: it uses the sample entries
- "The page opens on port 3000." | package.json:7 | `npm run dev`: opened on 3000
- "Tests: 9 tests cover the verdicts, the adapters, the version numbers, the drawn components and the API." | tests/release.test.ts:13 | `npm test`, 9 tests passed
- "The release is now safe, as 2.5.0." | lib/release.ts:102 | ticked both adapters: 2.5.0 (minor)
- "The release has two changes and is blocked: 3 entries would break." | components/Desk.tsx:7 | pressed Reset sample data: 3 entries

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- `npm run build` with `npm start` behind a real pipeline: only the API call itself was tried.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
