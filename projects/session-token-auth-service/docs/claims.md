# Claims checked

- "Refresh tokens are stored as hashes and work once." | src/auth.ts:127 | script: the raw refresh token is not in the stored families or index; a second use is refused
- "A reused refresh token revokes the whole session." | src/auth.ts:156 | live steps: replay gave refresh_reuse, the next refresh session_revoked
- "A token needs the right algorithm, key and signature." | src/auth.ts:109 | script: alg none gave bad_alg, edited claims bad_signature; live: retired key gave unknown_kid
- "A token that names no algorithm, or has edited claims, is rejected." | src/auth.ts:109 | same script
- "The permission check reads the session state." | src/auth.ts:179 | script: after logout authorize gave session_revoked while verify still passed
- "A staff token stays in its own tenant, apart from support reading orders." | src/auth.ts:193 | live steps 1 and 2; script: a service token read harbor-tacos orders (the stated limit)
- "301 s" | public/index.html:29 | live step 4: expired
- "four roles" | src/auth.ts:4 | read the permission table

## Not run

Every Try it step was run on the live address; npm test passed 8 of 8.

## Pictures

Pending.

## Unsure

Nothing.
