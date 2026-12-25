# Claims

- "The database decides which rows the document shows." | lib/desk.ts:30 | Chromium: counsel, owner and candidate saw different notes on the same page; view() queries carry no user filter
- "The main review rules live in the database." | supabase/migrations/0002_rls.sql:109 | psql as app_user: owner approve, draft delivery, publish with an unapproved item and editing published text were each refused; counsel editing approved text returned drafted; publish policy at line 62
- "Changing an approved item sends it back to draft, publishing needs each item approved, and a published item's text is locked." | supabase/migrations/0002_rls.sql:109 | same runs
- "The limit: two changes made at the same moment can slip past the publish check, and the note needed to request changes is checked by the app only." | lib/desk.ts:99 | second reader: an uncommitted owner edit committed after counsel published left a published document with a drafted item (SQL); read of decide()
- "The access table comes from queries, not from a second copy of the rules." | lib/desk.ts:53 | read matrix(); app table changed after publishing and sending
- "The limit: it covers one document and the sample people." | lib/desk.ts:53 | app: the new brand's owner had no column
- "The signing date leaves 14 full days after receipt." | lib/desk.ts:130 | app: received Dec 25, earliest signing Jan 9; npm test case for the date

## Not run
- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build with a local PostgreSQL.
- docker build: not run.

## Pictures
Pending.

## Unsure
None.
