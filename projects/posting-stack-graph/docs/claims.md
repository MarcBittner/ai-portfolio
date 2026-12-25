# Claims

- "A model claim needs a quote from the post." | src/stackgraph/extract.py:91 | test_model_claims_need_a_real_quote; read verify()
- "A technology claim needs its name, or a known spelling of it, in the quote." | src/stackgraph/extract.py:91 | read verify(); projects branch checks quote only
- "A new name is not checked for being a technology." | src/stackgraph/extract.py:91 | live page Extract kept a model name outside the list
- "Rules answer without the model." | src/stackgraph/api.py:80 | test_api with no gateway
- "Accounts: filter by project signal and technology, see up to 12 companies, and open up to 6 posts behind a count." | src/stackgraph/queries.py:43 | live page
- "Data: 30,000 posts from 120 companies, generated from a fixed seed and opened read only." | src/stackgraph/data.py:20 | live page compare: 30,000 posts; 12 prefixes times 10 suffixes

## Not run
- None.

## Pictures
- Pending: a later script takes docs/main.webp and docs/after.webp from the live address.

## Unsure
- None.
