# weather-api-gateway-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://weather-api-gateway-desk-demo.tanglement.dev

![gateway desk with a blocked release and a rate limit alert](docs/screenshot.png)

A company sells weather forecasts through an API, and its customers build on it. One careless gateway change can cut a customer off, one busy client can flood the service, and a forecast can disagree with what the radar saw. This demo shows all three: it decides who gets through, refuses a release that would break someone, and marks forecasts that need a second look. All customers, sites and readings are invented.

## Try it

1. Press **Reset demo**. Leave **Customer** on *Ridgeline Farms (Starter)*, then press **Send request**. You see `200` and `4 of 5 calls left this minute`.
2. Press **Send 10 in a row**. The answer turns to `429` with a retry time, and section 3 raises an alert.
3. Set **Operation** to *Observations* and press **Send request**. You see `403`: the Starter product does not include it.
4. In section 2 press **Remove v1**, then **Check change**. It is blocked and names the customers it would break. **Publish** is refused too.
5. Press **Give Starter observations**, then **Publish**. Press **Send request** again and you get `200`.

## Why it is built this way

- Products, keys, versions and limits live in one `gateway.json`, so a gateway change can be reviewed and tested like code.
- A release is compared with production before it goes live. Removing anything a customer uses, or lowering a limit, is blocked; additions publish.
- Permission is checked before the rate limit, so a customer is told "not in your plan" instead of "slow down".
- Version 1 keeps its old response shape and sends `Deprecation` and `Sunset` headers. New fields such as `dataQuality` go only into version 2.

## Technical details

- C# on ASP.NET Core 8 (minimal API), one Docker image, no database.
- The gateway policies are written in the service, in the role a managed gateway such as Azure API Management would play. Subscription keys use its `Ocp-Apim-Subscription-Key` header.
- Each call gets a request id and a structured log line. Counts, p95 time and alerts cover the last 15 minutes.
- OpenAPI documents at `/openapi/v1.json` and `/openapi/v2.json` are generated from the published configuration.
- State is in memory: it resets on restart and visitors share it.
- Tests: xUnit for the policies, the sliding rate limit, the release check and the HTTP responses, run in CI.
- Not included: a real API Management instance or its XML policies, OAuth or JWT sign-in, infrastructure as code for Azure, real weather or radar files (GRIB, NetCDF). The release and admin endpoints are open because this is a demo.

```sh
docker build -t weather-api-gateway-desk . && docker run -p 8080:8080 weather-api-gateway-desk
```
