# Claims

- "A file with a wrong header or count is held whole." | src/pcf/records.py:60 | live app held the truncated and renamed-column files; test_bad_deliveries_queue_nothing passed
- "Nothing from it is queued." | src/pcf/pipeline.py:33 | test_bad_deliveries_queue_nothing passed
- "A repeat of an accepted file is skipped." | src/pcf/pipeline.py:28 | live app: sending the claims file again said duplicate
- "An older or equal version changes nothing." | src/pcf/store.py:39 | test_out_of_order_and_redelivery_do_not_change_the_result passed; live log showed no-op for the late v2
- "It is tried three times, with a longer wait each time on a simulated clock, then parked as a dead letter." | src/pcf/pipeline.py:66 | live log showed next in 30s, 60s, 120s for the poison event
- "A claim waits for its member." | src/pcf/pipeline.py:52 | test_claim_before_roster_dead_letters_then_replays passed; live app parked C5 then applied it after redrive
- "An event must carry a matching signature." | src/pcf/api.py:96 | live app rejected the tampered event; test_webhook_checks_the_signature_of_the_raw_body passed

## Not run
- none of the Try it steps: walked on the live address on 12-24

## Pictures
pending

## Unsure
none
