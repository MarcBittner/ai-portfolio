# Claims

Each sentence a visitor can read, and the check beside it (`tests/test_gate.py`).

- "Change one byte ... The signature check refuses the bundle and names the file." | test_one_changed_byte_is_refused_and_named
- "Release 2.5.2 names one image by a tag ... refused." | test_an_image_by_tag_is_refused
- "Release 2.5.0 ... past its due date. The gate stops it." | test_an_overdue_finding_stops_until_a_dated_deviation
- Due dates follow VDR-TFR-PVR or the catalogue date. | test_due_dates_follow_the_table_and_the_catalogue
- "The customer allows changes only in a window." | test_the_release_waits_for_the_window
- "The cluster goes back to the last good digests." | test_a_failed_health_check_rolls_back_and_costs_budget
- "Download the POA&M list and the evidence pack from this run. SHA256SUMS.txt lets an assessor check each file." | test_downloads_come_from_the_visitors_own_run
- "Ed25519" | test_ed25519_matches_rfc_8032_test_2
- "Nothing you pick leaves this page's own server." | Content-Security-Policy default-src 'self' (test_wrong_input_names_the_field_and_pages_answer); the server code makes no request.
