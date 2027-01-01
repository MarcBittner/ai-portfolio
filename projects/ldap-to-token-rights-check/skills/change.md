# Change: LDAP sign-in to signed access tokens

## Input
The sign-in class, the accounts and groups in the directory, and a rule for writing groups into tokens.

## Steps
1. Replace the sign-in class only. Keep endpoints, tables and callers as they are.
2. Validate each token as RFC 9068 section 4 requires: type, issuer, audience, signature, expiry.
3. Fix the signing algorithm in code.
4. Ask the issuer whether the account still exists, so a removed person stops at once.
5. Give every job its own client-credentials token.

## Known failure modes
- Only listed groups are copied, so rights held through another group are lost.
- Two groups are merged into one name, so some people gain rights.
- A token outlives the account unless the issuer is asked.

## Check that proves the output
`CompareTest.copyingOnlyListedGroupsTakesOneApprovalAway`, `CompareTest.badTokensAreRefused`
