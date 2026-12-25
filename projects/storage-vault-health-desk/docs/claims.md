# Claims

- "A model draft is screened." | src/vaulthealth/brief.py:39 | ran the eval: each bad brief rejected
- "A restart that leaves no spare is refused." | src/vaulthealth/api.py:96 | walked step 3; read apply
- "No paging alert, no incident." | src/vaulthealth/brief.py:92 | walked step 5
- "If a vault being restarted would have no spare piece meanwhile, the approval fails." | src/vaulthealth/plan.py:18 | walked step 3
- "Alerts: a rack alert needs 3 machines down together." | src/vaulthealth/detect.py:48 | read alerts()
- "A drive batch alert needs 5 failures at 3 times the rate of the rest." | src/vaulthealth/detect.py:10 | read alerts()

## Not run
- Live address: none answers, so the steps were run on a local server with headless Chromium.
- A real gateway: none configured here.

## Pictures
pending

## Unsure
none
