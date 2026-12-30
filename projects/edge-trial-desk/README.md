# Edge trial desk

A proof-of-value trial for a bot filter, the way a sales engineer runs one: find what stands in the
prospect's traffic path, place the filter, tune it on an hour of requests, and write the readout.

The ticket shop, its traffic and every address are invented. The filter is a small rule set written
for this demo, not any vendor's product.

**Live demo: [edge-trial-desk.demo.tanglement.ai](https://edge-trial-desk.demo.tanglement.ai)**

## Try it

1. The first policy (address limit, datacenter, page script) stops the partner feed, the search crawler
   and every mobile app user.
2. Tick the three "let through" boxes and **App SDK shipped**, add the tool-name, sign-in and cart
   rules, set the address limit to 500 and turn on the challenge: all three criteria are met. The one-guess-per-address sign-ins still get through.
3. Switch the readout between the security engineer and the executive sponsor.

## How it works

- `traffic.py` makes one fixed hour of requests: people, wanted automation and three kinds of bot.
- `rules.py` replays it against the policy. The rules never read which group a request belongs to.
- `advice.py` turns the discovery answers into a deployment plan with its gaps, an integration sketch
  for CloudFront, Nginx, Varnish or the application, and the readout. No language model.
- Limits: the replay knows the whole hour at once, so a live filter would act later than this shows.
  Who passes a challenge is assumed (people in a browser do, scripts and the app do not). The crawler,
  partner and agent marks are given, not verified here. The sketches are not tested against a live edge.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn edgedesk.api:app --app-dir src --port 8080
```
