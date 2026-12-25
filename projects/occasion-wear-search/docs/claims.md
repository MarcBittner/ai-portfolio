# Claims

- "Scores are shown in parts." | src/outfitsearch/static/app.js:29 | live app: each card lists its parts
- "At the default settings the mix scores no higher than either one alone, and the report shows it." | src/outfitsearch/evaluate.py:54 | live report: keyword 0.792, meaning 0.804, mix 0.792
- "Limits are filters, not hints." | src/outfitsearch/search.py:73 | live refine "cheaper": the six results were within $189
- "Only phrasings the parser knows are read, and Complete the look keeps the exclusions but not the price or colour." | src/outfitsearch/search.py:144 | read the parser and the look search
- "A ranking change is measured before it is trusted." | src/outfitsearch/evaluate.py:12 | live store boost 0.60: change -0.105, gate failed
- "The model's note is checked by code." | src/outfitsearch/stylist.py:20 | tests passed; live note passed the check
- "The page opens on the beach wedding search." | src/outfitsearch/static/index.html:16 | live app on load
- "Drag **Store boost** to 0.60 and press **Check relevance**." | src/outfitsearch/static/index.html:29 | live app: slider set to 0.60, gate failed
- "A purchase history appears, and Velvet Party Slip enters the results." | src/outfitsearch/catalog.py:40 | live app
- "After a few seconds an \"up to $189\" chip appears and the six dresses are within it." | src/outfitsearch/intent.py:66 | live app
- "Ranks up to six items for a described look" | src/outfitsearch/search.py:95 | live app
- "Scores your ranking settings on 20 labelled queries against the baseline" | src/outfitsearch/catalog.py:44 | live report
- "A model is asked for two sentences about the top items" | src/outfitsearch/stylist.py:44 | live app; the model is asked for two sentences
- "68 items." | src/outfitsearch/catalog.py:25 | counted the lines of catalog.txt

## Not run
- `pip install -e '.[dev]'` was run as `uv pip install` into a fresh environment.

## Pictures
pending

## Unsure
none
