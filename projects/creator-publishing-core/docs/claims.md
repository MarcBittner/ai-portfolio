# Claims

"Attack script" means GraphQL requests to `npm start` on a copy of the folder.

- "Press **Schedule in 1 hour** on \"Spring launch\": the count reaches 5 / 5." | lib/billing.ts:40 | ran the step locally: Spring launch scheduled, the next refused with "5 used"
- "In **Acting as**, choose the owner, open **Billing** again and press **Create upgrade invoice** for pro ($18.00 right after a fresh start)." | lib/billing.ts:161 | ran the step locally: "opened for $18.00"
- "The model only drafts a caption." | lib/graphql.ts:290 | read the resolvers: `draftCaption` returns text and writes nothing
- "It does not schedule or publish." | lib/captions.ts:46 | same
- "Roles are checked on the server." | lib/permissions.ts:54 | ran locally: billing and run due posts refused for the creator
- "The limit: there are no passwords, so a visitor can pick another member, and resetting the demo needs only a sign-in." | lib/graphql.ts:361 | attack script: the viewer's reset returned true
- "Scheduling a draft when the month's count is full is refused." | lib/posts.ts:186 | ran locally: QUOTA_REACHED
- "A redelivered payment event is ignored." | lib/billing.ts:240 | ran locally: redelivery reported duplicate=true
- "After the first delivery, the same event id or a second event for that invoice changes nothing." | lib/billing.ts:250 | attack script: a second event id for a paid invoice gave applied false
- "The limits: two sent at the same moment can both apply, and an older unpaid invoice can be paid later and move the plan back down." | lib/billing.ts:276 | attack script: paid agency, then the older pro invoice, plan became pro
- "A publish attempt is claimed once." | lib/scheduler.ts:81 | ran locally: a third run published nothing
- "A job run is unique for a channel target and attempt number, and a target fails after three attempts." | lib/scheduler.ts:8 | `npm test` scheduler tests; unique index in lib/schema.ts
- "The allowance is checked at scheduling." | lib/posts.ts:194 | ran locally: QUOTA_REACHED; two requests sent at once both passed, hence the limit

## Not run

- The live demo: the old address answers 404. The Try it steps were run on a local build with `npm start`.
- `npm run dev` was not used for the Try it steps.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
