# Claims, for the reviewer

- "**An extracted value must match its page.**" | src/vsar/extract.py:29 | read verify(); 60 tests pass
- "**A model answer must quote the page.**" | src/vsar/ask.py:59 | read _model_check(); not tried with a live model
- "**A correction must cite a page.**" | src/vsar/api.py:171 | read review handling
- "Terms read from the documents, with their source page" | src/vsar/corpus.py:1 | live page
- "A custom build is spread over 24 months." | src/vsar/advisor.py:9 | read AMORTIZE_MONTHS
- "Without a known term, the best sentence is returned only when it covers 80% of the weighted question words." | src/vsar/ask.py:17 | read THRESHOLD

## Not run
- The Docker image was not built.
- The model check on the Ask tab and the model memo were not pressed on the live page.

## Pictures
- pending

## Unsure
- none
