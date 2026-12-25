# Claims checked for the README

- "Six attacks work on the code as found, and all six are blocked with the fix." | src/payauthz/engine.py:57 | pressed Run the attacks on the live page: 6 of 6
- "Shows both handlers and both responses, and lets you send the request as one of six callers" | src/payauthz/data.py:20 | GET /api/endpoints lists six callers
- "Code decides what is a bug." | src/payauthz/engine.py:47 | ran engine.run_all with no gateway set
- "The fix is one library that refuses unlisted actions." | src/payauthz/service/authkit.py:4 | called create_transfer on the fixed code with amount -5000000 as olive: allowed
- "**Comparison:** on this sample, the replay finds six of six bugs." | src/payauthz/engine.py:80 | live page: 6 of 6 against 2 of 6
- "A keyword scan for handlers that never raise `Forbidden` finds two, with two false alarms." | src/payauthz/engine.py:70 | engine.evaluate(): 2 found, 2 false alarms
- "Of two look-alike endpoints, one turns out not to be exploitable and one is open on purpose." | src/payauthz/data.py:52 | live page: get_balance has an attack that fails; get_fx_rate has no attack
- "Runs prepared requests on eight endpoints, on both versions of the code" | src/payauthz/data.py:30 | live page: 8 of 8 normal requests
- "A model's description is screened." | src/payauthz/engine.py:102 | engine.check_description rejects the 40 draft; "authkit fixes every bug forever." passes
- "The model does not decide whether a reported bug is real." | src/payauthz/api.py:135 | pressed Triage and reproduce on the live page: model picked get_transfer, the replay gave the result

## Not run
- The model paths against a local gateway: none here. They were run on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
