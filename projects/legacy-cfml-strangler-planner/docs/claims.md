# Claims

"Stand-in" means a local fake gateway whose reply was set by hand, on a local copy of the app.

- "Findings and waves come from code." | src/strangler/cfml.py:56 | scanned and planned with no gateway set: same five waves
- "A model's query line is screened before it is used." | src/strangler/port.py:117 | stand-in replies: a template literal was rejected; evaluate drafts 9 of 9
- "A readiness note is checked against the plan." | src/strangler/narrate.py:38 | stand-in replies "99" and [W2] only: both rejected
- "Limit: a figure spelled in words passes, as does a real figure in the wrong place." | src/strangler/narrate.py:46 | stand-in replied "seventy percent" and a wrong wave date built from known numbers: both kept
- "Planned dates skip the enrollment freeze." | src/strangler/plan.py:21 | plan from 2027-10-20: second wave moved to 2028-01-17
- "No wave lands from 1 November to 15 January, or on a Friday or weekend." | src/strangler/plan.py:22 | built plans from two start dates; read next_cutover
- "Waves: modules with no card data, health data or stored procedure go first, then health data, card data and stored procedures, busiest first within each." | src/strangler/plan.py:27 | built the default plan
- "Each wave is planned 14 days after the last, then moved past blocked days." | src/strangler/plan.py:61 | default plan dates 14 days apart
- "Above 70 percent is warn and above 85 percent is page." | src/strangler/plan.py:44 | 75% showed warn, 56% ok, 90% page
- "Data: the eval uses 13 labelled snippets written apart from the sample modules, plus 9 fixed drafts." | src/strangler/evaluate.py:14 | ./run.sh eval: 13 snippets, 9 of 9 drafts
- "The system, its five modules and its traffic figures are invented." | src/strangler/samples.py:20 | read the samples
- "Limit: a procedure name in single quotes is missed." | src/strangler/cfml.py:11 | pasted insert into cards(card_number): no PCI; pasted procedure='dbo.sp_X': not refused
- "The sample payment module loses its card columns." | src/strangler/tsql.py:58 | ported take_payment.cfm: card_number, card_exp, cvv removed
- "Porting `take_payment.cfm` removes the card number, expiry and security code and binds a token parameter." | src/strangler/port.py:66 | ported take_payment.cfm in the page
- "Limit: a pasted insert written another way, such as with bracketed column names or no column list, can keep card values." | src/strangler/tsql.py:46 | second reader pasted both forms: card values kept
- "For example, a draft without `pool.query`, with `${`, or with more than three lines of code is rejected." | src/strangler/port.py:85 | read the three branches; stand-in template literal rejected
- "The SQL itself is not compared." | src/strangler/port.py:85 | stand-in replied a DELETE: kept
- "A note that does not cite the first wave in brackets is rejected." | src/strangler/narrate.py:36 | stand-in reply with [W2] only: rejected

## Not run

- The live address: this session's network refuses the host. Try it was run on a local copy in Chromium.
- A real model gateway: a local stand-in was used.
- The Dockerfile was not built.

## Pictures

Pending, added later by a script: docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
