# Claims

- "A score below the floor stops a rule." | src/arbiter/proxy.py:149 | stub Ollama: rules with score 0.9935 rerouted at floor 0.92; after PUT /rules dropped the scores they stopped
- "Observe mode applies no rules." | src/arbiter/proxy.py:149 | stub Ollama: observe served the requested baseline; an unknown id went to local; a 500 upstream gave 200 with [offline]
- "The log does not store prompt or answer text." | src/arbiter/store.py:27 | read the schema
- "Exact repeats can come from cache." | src/arbiter/proxy.py:126 | repeat gave strategy response-cache, also with a different response_format
- "Served costs use list prices held in the registry." | src/arbiter/cost.py:19 | simulate with a stand-in: note says priced as a projection
- "The page sends 65 requests, the 60 plus repeats." | src/arbiter/traffic.py:103 | pressed the button in a headless browser: Requests 65
- "Limit: if the judge gives no score, text checks decide alone, and the simulator can build a rule from one comparison." | src/arbiter/api.py:181 | read; rules showed samples 1
- "A rule then reroutes only if its score is 0.99 or more." | src/arbiter/proxy.py:149 | read the floor test
- "Price-list projection" | src/arbiter/store.py:197 | three scenarios shown in the browser
- "Re-prices measured token counts at three list-price pairs" | src/arbiter/store.py:197 | three scenarios shown in the browser
- "With the mode on observe or route and the cache on, this applies at temperature 0, for 15 minutes." | src/arbiter/cache.py:77 | read ttl 900 seconds

## Not run

- The live address: this session's network refuses the host. The Try it steps were run on a local server with a headless browser and no model, so step 2's rules were checked with a stub Ollama through the API.
- Real model providers: a stub stood in.
- "Measure on my Ollama" and "Save rules" were not pressed; saving was run as PUT /rules.

## Pictures

pending

## Unsure

none
