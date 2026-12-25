# Claims checked

- "A share cannot go up while a check on that page fails." | lib/migration.ts:79 | live step 1: 50% refused; npm test "blocks sign-in until old pages accept the session"
- "A visitor already on a new page stays there as the share grows." | lib/migration.ts:26 | npm test "keeps a visitor on the same side as traffic grows"
- "The new pages accept the old sign-in cookie." | lib/session.ts:44 | npm test; read the fallback in read()
- "Removing an old page needs 100 percent and passing checks." | lib/migration.ts:85 | npm test "removes an old page only at 100 percent, and then cannot roll back"
- "Sets the share of visitors sent to each new page: 0, 10, 50 or 100 percent" | lib/migration.ts:4 | read STEPS; live buttons
- "and 0 signed out on the next page" | lib/migration.ts:103 | live step 3

## Not run

Every Try it step was run on the live address. npm ci, npm test, npm run build and npm start were run.

## Pictures

Pending.

## Unsure

Nothing.
