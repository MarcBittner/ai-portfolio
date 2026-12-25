# Claims checked for the README

- "Rules read the reply first." | src/checkcall/reader.py:65 | the clear answer on the local app was read by "rules reader"
- "A model is asked when the rules find no city or no arrival time." | src/checkcall/reader.py:65 | pytest test_model_fills_only_what_rules_miss; on the live address the No ETA reply shows "gaps checked by" a model
- "The model's city and time are filtered." | src/checkcall/reader.py:51 | pytest test_model_cannot_add_a_city_or_time_the_dispatcher_did_not_say
- "The limit: that test is loose, and it does not check that the model read the time correctly." | src/checkcall/reader.py:54 | called reader.read with a fake model and "been driving 5 hours": the model's ETA two days out was kept
- "Three checks run before the agent saves on its own." | src/checkcall/checks.py:9 | impossible ETA and LD9310 replies were held on the local app
- "The rules read only the first load number in a reply is read, written like LD-9310 or LD9310, and a later reply's number replaces it." | src/checkcall/reader.py:29 | replied "Load LD9310": held. The second reader named LD-4821 before LD-9310 and passed
- "A call sends at most one shipper update." | src/checkcall/schema.sql:34 | shipper down then Retry: one update
- "Pressing Call carrier again starts a new call, which can send another update for the same load." | src/checkcall/agent.py:153 | two calls on LD-4821 left two rows in shipper_updates
- "A waiting call keeps its state." | src/checkcall/agent.py:135 | the follow-up call waited between two requests and resumed
- "A restart of the app or Reset sample data clears it." | src/checkcall/schema.sql:1 | read setup(): it drops the tables; pytest checks a call is gone after reset
- "The tests and every start of the app drop and rebuild its tables there." | src/checkcall/db.py:38 | read reset() and schema.sql; setup() runs at startup
- "If the city or time is still missing after two replies, a person takes over." | src/checkcall/agent.py:13 | replied "Busy." then "Later.": held, approve refused with 409

## Not run

- The Try it steps were run with a headless browser on the live address.
- Run it was run on a copy of the folder with Python 3.13, PostgreSQL 16 and port 8083, not 3.11, 15 and 8080.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
