# Deal readiness for IT services companies

For a managed services, consulting or business services company that may be sold: what a buyer will count, what they will take out, and what can hold up the deal.

All companies, figures and multiples are made up. It is not a valuation or advice.

**Live:** https://deal-readiness-desk-demo.tanglement.dev

## Try it

1. Press **Guided tour**, or pick one of the three companies.
2. Change revenue or margin by line: recurring share, gross margin and concentration follow.
3. Tick **proof** on an add-back. Only proven amounts reach adjusted EBITDA.
4. Read the steps from the starting multiple to the indicated range.
5. See what can hold up the deal, sorted by when to deal with it, and press **Write the note**.

## Rules it applies

- The starting multiple is weighted by gross profit per kind of revenue, so low-margin resale counts for little.
- A largest customer above 15% of revenue, or a top five above 50%, lowers the multiple.
- Each ticked risk lowers it too; it never goes under 3x.

The rules are plain code in `src/dealready/engine.py`; no model is involved.

## Run

`./run.sh`, then http://localhost:8080. Tests: `pip install -e '.[dev]' && pytest`.
