# Verification: same answers before and after

## Input
Both builds of the application, the same tables and the same accounts.

## Steps
1. Sign every account in against the old version and hold a token for the new one.
2. Remove the account that leaves, after its token was issued.
3. Send every request and job as every account, at each money limit and one cent above it.
4. Roll the database back after each request.
5. Stop the release on any answer that differs.

## Known failure modes
- Testing only people who should be allowed hides rights that were gained.
- Testing round amounts only misses the edge of a limit.
- A job account is forgotten because no person signs in with it.

## Check that proves the output
`CompareTest.everyPersonTriesEveryActionAndEveryLimit`, `CompareTest.withoutAskingTheIssuerTheRemovedPersonKeepsRightsAndTheReleaseStops`
