BACK 9

3 of 10 projects have no false line: `campaign-handoff-desk`, `cell-fade-explorer`, `creator-earnings-pipeline`. The other seven hold 9 false lines.

A browser was used (headless Chromium), but only on local copies started with each Run it block. The live addresses are refused by this session's network, so **Try it not walked** on the live site for all ten. Locally, each step of all ten worked as written, without a model key or gateway. The live demos may differ, for example if one has a key.

**Pictures block the merge in all ten:** each README points at `docs/main.webp` and `docs/after.webp`, and neither file is on the branch (`docs/claims.md` says "Pending"). Pictures and captions could not be reviewed.

Read: `claude/readme-w2-07-ol8rah` at 408586847dae0630c2cd364b9465f37167f97605.

| project | false lines | vague lines | Try it | check |
|---|---|---|---|---|
| campaign-context-layer | 2 | 2 (pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| campaign-handoff-desk | 0 | 4 (2 are pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| cell-fade-explorer | 0 | 2 (pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| creator-earnings-pipeline | 0 | 2 (pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| crew-time-golive-desk | 1 | 3 (2 are pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| hl7-cutover-parity-desk | 1 | 3 (2 are pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| joiner-leaver-scim-desk | 1 | 2 (pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| loan-quote-load-desk | 1 | 2 (pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| servicenow-agent-guardrails | 1 | 2 (pictures) | not walked (local copy: ok) | fails: 2 pictures missing |
| site-launch-path | 2 | 6 (2 are pictures) | not walked (local copy: ok) | fails: 2 pictures missing |

check.py also printed address faults in all ten. They come from this session's network refusing the hosts, so they say nothing about the addresses. There was no other kind of fault.

## FALSE

Code paths are relative to the project folder.

- `projects/campaign-context-layer/README.md:36` | FALSE | "Row counts for raw, cleaned and published tables, and the rows set aside" | The Pipeline layers card shows only Layer, Model and Rows. The rows set aside are listed under **Data quality tests** (src/campaigndesk/web/index.html:59-60, 103-107).
- `projects/campaign-context-layer/README.md:45` | FALSE | "A client name the app does not know is ignored, and you get the total for all clients." | Not when the name contains "hospital", "client" or "health system", which are words for the client split (dbt/metrics.yml:29, src/campaigndesk/context.py:44-47). "spend for Acme Hospital" returned three rows, one per known client. "spend for Acme Medical" did return the total.
- `projects/crew-time-golive-desk/README.md:33` | FALSE | "suggests a fix for each problem" | An unmapped field or a field mapped twice gets no suggestion and no button: "No column is mapped to Cost code." showed none (src/golive/core.py:15-21, web/app.js:50). Bad cells do get one.
- `projects/hl7-cutover-parity-desk/README.md:35` | FALSE | "The message as received, and as each engine sends it" | The panel shows two texts, "Old engine sent" and "HealthConnect sends". The received message is not there (src/paritydesk/static/index.html:117-118).
- `projects/joiner-leaver-scim-desk/README.md:42` | FALSE | "It is the difference between the HR record and each account" and "a signed leaver event sent again after a rehire cut the person off again" | For an active person the plan compares groups and the Mac's setup, not whether the account is active or the Mac is locked (src/jlsync/sync.py:42-62). Leaver, hire, leaver for one person: after the hire, all three accounts were still inactive and the Mac still locked, and only groups were added. The second leaver event removed only groups, because the person was never let back in. The "3 steps sent" in `docs/claims.md` are those three group removals. The honest limit is that a rehire does not reactivate accounts.
- `projects/loan-quote-load-desk/README.md:35` | FALSE | "Runs the load and lists each run with its result" | Only the last 8 runs are listed (src/loadq/pipeline.py:138). After 11 runs the first 3 were gone.
- `projects/servicenow-agent-guardrails/README.md:45` | FALSE | "After eight planning turns with no valid outcome, the incident is marked escalated" | Only if nothing is held. With a held action the outcome becomes `awaiting_approval` (src/snow_agent/agent.py:84-87). A test planner that asked for `reset_mfa` and then never finished stopped after 8 turns with `awaiting_approval`.
- `projects/site-launch-path/README.md:12` (to 13) | FALSE | "a lease, a design, several permits, construction, equipment and test flights, each owned by a different team" | Teams are shared: Real Estate has the lease and the zoning permit, Construction the building permit and construction, Flight Operations the airspace permit and the test flights (src/sitepath/plan.py:7-18).
- `projects/site-launch-path/README.md:37` | FALSE | "Stage \| 12 tasks in six stages, with those that set the date marked" | **Stage** on screen is a column of the site table with one current stage (web/src/App.tsx:41, 46). The 12 tasks are on a board with no title of its own, below the site (web/src/SiteDetail.tsx:82-108).

## VAGUE

Pictures, all ten: the file does not exist, so the caption cannot be proven. The first line is `main.webp`, the second `after.webp`.

- `projects/campaign-context-layer/README.md:20`, `:47` | VAGUE | picture lines | files missing
- `projects/campaign-handoff-desk/README.md:18`, `:43` | VAGUE | picture lines | files missing
- `projects/cell-fade-explorer/README.md:20`, `:47` | VAGUE | picture lines | files missing
- `projects/creator-earnings-pipeline/README.md:18`, `:47` | VAGUE | picture lines | files missing
- `projects/crew-time-golive-desk/README.md:18`, `:44` | VAGUE | picture lines | files missing
- `projects/hl7-cutover-parity-desk/README.md:18`, `:46` | VAGUE | picture lines | files missing
- `projects/joiner-leaver-scim-desk/README.md:17`, `:44` | VAGUE | picture lines | files missing
- `projects/loan-quote-load-desk/README.md:19`, `:50` | VAGUE | picture lines | files missing
- `projects/servicenow-agent-guardrails/README.md:18`, `:47` | VAGUE | picture lines | files missing
- `projects/site-launch-path/README.md:20`, `:47` | VAGUE | picture lines | files missing

Text:

- `projects/campaign-handoff-desk/README.md:32` | VAGUE | "Waiting days, working days, send-backs and hand work for each stage" | Waiting and working days are only the two parts of a bar. The number shown for each stage is the total (src/handoffdesk/static/index.html:109-112).
- `projects/campaign-handoff-desk/README.md:34` | VAGUE | "A six-item checklist before review" | Six items are checked, but the screen lists only those that fail (src/handoffdesk/static/index.html:156-160). All six appear only in the written SOP.
- `projects/crew-time-golive-desk/README.md:63` | VAGUE | "In memory, with the sample in `data.py`" | The three sample tickets are in `tickets.py` (src/golive/tickets.py:15).
- `projects/hl7-cutover-parity-desk/README.md:88` | VAGUE | "or lacks a segment the feed needs, is refused with a reason" | It does not say which. An admit message without PV1 is accepted until the ward fix is applied (src/paritydesk/hl7.py:65-66), and a lab message with only a header is accepted.
- `projects/site-launch-path/README.md:28` | VAGUE | "fill in **Reason for override**" | That name is only the field's hidden label. The reader sees "Reason (10+ characters)" (web/src/SiteDetail.tsx:100).
- `projects/site-launch-path/README.md:38` | VAGUE | "Who did what on the site" | Only the last 20 entries are shown (src/sitepath/api.py:63).
- `projects/site-launch-path/README.md:44` | VAGUE | "The sender has to send it again under a new ID." | A person can also close the task with **Override**, as line 93 of the same README says.
- `projects/site-launch-path/README.md:93` | VAGUE | "permits and equipment have no **Complete** button" | The electrical inspection has none either (src/sitepath/plan.py:14).

The first three lines are clear to a person who is not an engineer in all ten. No filler was found.

## What was run

- Install and tests from each Run it block, on Python 3.13: all passed. pytest counts: context 7, handoff 6, cell fade 10, creator 16, crew 5, HL7 14, joiner-leaver 10, loan 8, ServiceNow 8, site 10 (on a real PostgreSQL). Also Jest 5 for cell fade and Vitest 4 for site, with both web builds.
- `docs/claims.md`: the measured results I repeated came out as listed, including the joiner-leaver "3 steps sent", which does not support its sentence.
- Not run: `iris/verify.sh`, the Dockerfiles, and a real model or gateway.
- The ten projects differ from main only in `README.md` and `docs/claims.md`. The branch also carries four earlier commits that touch `cache-readiness`, `agent-write-preflight` and `classic-release-yaml-cutover`. The last two are the same as on main. `cache-readiness` differs from main, so look at it before merging.

## What check.py should have caught

It caught none of the 9 false lines. Possible additions:

1. **Lists cut short** (loan:35, site:38): when a row says "each", "lists" or "who did what", warn if the code behind it has `LIMIT n` or a slice such as `[:8]`.
2. **"each" and "every" in rows and bold claims** (crew:33, site:12): ask for a `docs/claims.md` line, as for "never" and "all". Crew's `suggestion` can be `None`, which a claims line would have to face.
3. **Row name against its panel** (context:36, hl7:35, site:37): in a "What it does" table, a name passes if it is anywhere in the code. Require a heading, and print the headings and column names under it for the reviewer. "Stage" is only a table column.
4. **Field names in Try it** (site:28): warn when a name exists only as an `aria-label`.
5. **Outcome words** (servicenow:45): when a sentence says something is marked with a status, list each place in the code that sets or overwrites that status.
6. joiner-leaver:42 and context:45 need a run with a chosen input. A claims line should record the state after each step, not only the number of steps.

Minutes spent: about 10.
