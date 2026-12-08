# state-id-program-architect

What a senior engineer brings to a state agency that wants to issue digital identity credentials, as a working tool. A state has requirements from statute and policy (no tracking of where a licence is shown, works with no signal, meets the accessibility standard), a funded budget and a go-live date. This tool takes the design choices (credential format, wallet, revocation, how the old records system is connected, where it is hosted, how keys are held), checks every requirement, the budget and the schedule, finds the cheapest design that works, and says what it costs to close the gap when none does. It then drafts the director's briefing and answers the questions an executive would ask. The code decides every verdict and number; an AI only words them, and its numbers are checked.

**Live:** https://state-id-program-architect.demo.tanglement.ai · Three fictional agencies, synthetic figures.

## Try this (about 3 minutes)

1. Press **1. Check the vendor's proposal**. The motor vehicles agency's proposal fails six checks: it logs every verification (against the privacy statute), replaces the records system the agency cannot replace, keeps signing keys in software, and costs $2.27 million against $1.15 million funded.
2. Press **2. Find the cheapest design that works**. The search over all 8,748 designs meets every requirement for $1,120,000, but takes 42 weeks against the 40 allowed, because the state-built wallet needs a competitive bid. The page prices the ways out: fund two more weeks, or drop the accessibility requirement (which would save $360,000 and 22 weeks, and is a policy decision the tool refuses to take).
3. Press **3. Brief the director**. A model words the situation in four sentences. Every figure in its text must appear in the facts shown under it, otherwise the plain computed text is shown and the label says so.
4. Press **4. Answer an executive's question**. "Why not replace the old records system?" answered from the costs and the bid rule. Try the other questions, or type your own.
5. Press **5. Add a rule from policy text**. A sentence from a policy memo ("must be usable with a screen reader") becomes a requirement on the professional licensing board, which was ready a moment ago, and the program is rechecked: it is no longer.
6. Press **6. Eval**. 18 hand-labelled design changes, a search check against random designs, and 17 policy sentences.

Switch to the benefits agency to see a different shape: every requirement can be met, but it costs $90,000 more than was funded. The licensing board starts from a proposal that fails and ends ready.

## Why it is built this way

- **Requirements are code.** "Statute bans tracking" becomes a rule that a design either passes or fails, with the reason shown. The conversation with a customer is then about which requirement to keep, not about whose spreadsheet is right.
- **The tool prices choices and leaves the decision to the agency.** When requirements and limits cannot all be met it lists the ways out with their cost and time, including dropping a requirement, but never picks one.
- **The model words, the code decides.** A model reply is kept only if every figure appears in the facts it was given; the page says which model answered, or that offline rules did.
- **Sequenced delivery with real procurement.** Any single line over $250,000 needs a competitive bid that adds 12 weeks, which is what makes the wallet decision the schedule's critical path.

## Run locally

```bash
cd projects/state-id-program-architect
./run.sh setup
./run.sh serve     # http://127.0.0.1:8032
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database; the server is stateless and the page sends its current design with each request.
- `rules.py` evaluates a design (nine decisions, each with a cost and a duration) against the agency's requirements, the budget and the schedule. Decisions are grouped into three sequential phases, parallel inside a phase; an option over the procurement limit adds a bid period to its phase. `recommend` scores all 8,748 combinations by (requirement failures, cap failures, cost, weeks) and caches the result; when the caps cannot be met it prices relaxing them, and prices dropping each requirement.
- `intake.py` maps a policy sentence to one of 11 requirements with keyword rules. When none match, a model may choose an id from the closed list; any answer off the list is discarded.
- `explain.py` builds the facts for the briefing and for five guided questions, asks the model through the shared gateway (`LLM_GATEWAY_URL`), and keeps its answer only when every number of two or more digits is in the facts. Offline, the facts are shown as written.
- `evaluate.py` is a regression guard, not an accuracy claim: the 18 design cases were worked out by hand from the option table, the search is compared with a seeded random sample, and the sentences were written by the same author as the keyword rules.
- Container: `Dockerfile`, listens on `$PORT`, `GET /health`, 256 MB.
- All agencies, statutes, prices and durations are invented for the demo; real programs need their own figures.
