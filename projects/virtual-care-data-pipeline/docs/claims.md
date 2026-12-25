# Claims, for the reviewer

- "**A bad row and a bad batch are handled differently.**" | src/caredata/engine.py:138 | live: 17 claim lines quarantined; a visit resend blocked publishing on no_double_booked_visit
- "**The last good build stays on screen.**" | src/caredata/engine.py:144 | live: after the resend the page said publish blocked and kept earlier numbers
- "**Model features are built as of the visit.**" | src/caredata/dbt/models/marts/ml_visit_features.sql:1 | live: 313 of 817 visits would differ under a service-date join
- "**Names stop at staging.**" | src/caredata/dbt/tests/no_identifiers_downstream.sql:1 | read the models: later patient-level tables select patient_key and no name column
- "so 17 claim lines sit in" | src/caredata/synth.py:91 | live page
- "240 patients, 720 care requests over 90 days, then three drops." | src/caredata/synth.py:12 | read PATIENTS and the history loop

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
