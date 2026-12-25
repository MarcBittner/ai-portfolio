# Claims

- "**A scan is identified by its id and checksum.**" | src/isono_health/pipeline.py:200 | ran locally: Duplicate upload, scan count unchanged
- "**The upload stores a chunk only after its SHA-256 digest matches.**" | src/isono_health/pipeline.py:220 | ran locally: Corrupt a chunk, rejected then accepted
- "**Access to an image is checked by role.**" | src/isono_health/pipeline.py:100 | ran locally: front desk denied
- "**A model version needs a passing evaluation to be promoted.**" | src/isono_health/pipeline.py:300 | read promote(); tests pass
- "The upload resumes from chunk 4." | src/isono_health/pipeline.py:300 | ran locally: resumed from chunk 4
- "the server starts with 30 invented scans." | src/isono_health/pipeline.py:150 | read _seed: 25 indexed, 3 queued, 1 interrupted, 1 dead letter
- "A scan out of the cache is shown a load time set by its size and storage tier: hot, after 30 days nearline, after 90 days coldline." | src/isono_health/pipeline.py:19 | read TIER_AGE_DAYS


## Not run
- No live demo exists, so the steps were walked on a local server.
- The npm, npx and pip lines were run in a copy of the folder.

## Pictures
pending

## Unsure
none
