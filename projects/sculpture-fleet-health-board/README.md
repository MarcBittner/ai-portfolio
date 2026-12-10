# Sculpture fleet health board

Hundreds of Linux controllers drive kinetic sculptures on other people's networks, and each one calls home over a VPN. This board shows which ones went quiet, whose certificate is running out, which layer of a broken piece actually failed, and whether a new release is safe to send to the rest. The fleet is invented and its telemetry is simulated.

Live: https://sculpture-fleet-health-board.demo.tanglement.ai

## Try it (about three minutes)

1. Look at the board: 240 controllers at eight sites. One whole site has stopped calling home.
2. Under "Something broke", pick the hotel site, read its three log lines, and press "Find the failed layer". The built-in rules answer at once, then a model; the page says who answered and which checks the answer passed. Try the museum bus fault too.
3. Read the certificate list: which ones can be renewed over the VPN and which need a person on site.
4. Roll release 2.9.0 to the canary. It fails on the ARM controllers and is rolled back.
5. Roll release 2.8.1, then promote it to a quarter of the fleet and then to every eligible controller. The page says what it held back and why.

## Why it is built this way

- A model can propose which layer failed, but the telemetry rules have to agree, every log line it cites has to exist, and it has to end in a recommendation. Otherwise the page shows the rule answer and says why.
- The recommendation in bold is the written playbook for that layer. The model's own wording is shown under it, because a small model can name the right layer and still give weak advice.
- The rules read from the outside in. A controller that cannot be reached says nothing about its motors, and a whole site going quiet at once points at the venue's network, not at twenty broken machines.
- A controller is left alone during show hours, with an open fault, or with a certificate about to expire, because an update that strands it means a site visit.

## Run it

```bash
pip install -e ".[dev]"
uvicorn fleet.api:app --reload                                   # http://127.0.0.1:8000, rules only
LLM_GATEWAY_URL=http://localhost:8080 uvicorn fleet.api:app      # with a model
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. Rollouts are computed per request, so one visitor cannot change what another sees.
- `domain.py`: the fleet, the layer rules, the canary picker (one eligible controller per site, alternating ARM and x86) and the three rollout stages.
- `diagnose.py`: the prompt, strict JSON parsing and the three checks. Model calls go through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`).
- Simulated: the controllers, the VPN, the certificates, the soak results and release 2.9.0's memory leak. No real device, bus or certificate authority is involved.
