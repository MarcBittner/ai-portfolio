# datacenter-telemetry-platform-slice

A thin, working slice of the platform underneath a data-centre operations product: one model of how a site is built (sites, halls, racks, sensors, readings, events), served through one versioned API to several operators who must never see each other's data, fast enough for a live console, and callable by an AI assistant as a set of tools.

**Live:** https://datacenter-telemetry-platform-slice.demo.tanglement.ai. All operators, sites and readings are synthetic: 3 operators, 108 sensors, about 93,000 readings over three days.

## Try it in three minutes

1. **Sign in** as an operator. The page shows the claims in the signed token: tenant, scope, expiry.
2. **Data model.** Show the version history: v2 added hierarchy and capacity and renamed one field. Call `/v1/assets` as an old client would: it still answers, as a projection of v2, and the check says zero old clients are broken.
3. **Isolation.** Press *Read another tenant's rack with this token*: 404, identical to an id that does not exist. Press *Run every check*: a foreign asset, series, tool call and ingest are all refused, a forged and an expired token are rejected.
4. **Latency.** *Run the latency check* times the live-console query (last 6 hours of raw readings) and a 72-hour analytical query two ways, against p95 targets. The hourly rollup answers 72 hours in a few milliseconds; the raw scan it replaces is slower and is shown next to it.
5. **Ingest.** With a write token, send a batch of readings, then send it again (counted as duplicates, nothing doubles), then send a bad batch: unknown sensor, wrong unit, a reading from the future and a malformed one go to a per-tenant dead-letter list with the reason.
6. **Assistant.** Ask "Which racks ran hottest in the last 24 hours?", power by hall, events, or the latest reading for a rack. The question is mapped to a tool, the tool runs with your tenant only, and the answer is built from the tool output. Ask for a rack that belongs to another operator and the tool refuses. The optional box lets a free hosted model reword the answer; its text is dropped if it contains a number the tool did not return.

## Why it is built this way

- **The tenant comes from the signed token and nowhere else.** A header or body that names a tenant is ignored. Every SQL statement is in one module and filters on the tenant; a test fails if any statement does not.
- **A foreign id is a 404,** so a caller cannot learn another operator's ids.
- **Model changes are published and checked.** The version history is served by the API, v1 is a projection of v2, and a test fails when a v2 change would break a v1 field.
- **Query plan follows the window.** Short windows read raw points, long ones read hourly rollups, as continuous aggregates do in a time-series database. The latency check shows both plans against a target.
- **Site data enters through a contract.** Validated per reading, idempotent on (sensor, time), rejects kept with the reason.
- **The assistant has no data access of its own.** It can only call the five declared tools, with the caller's tenant.

## Technical details

- Python 3.11, FastAPI, pydantic; HMAC-signed bearer tokens (HS256-style, stdlib).
- Storage is in-memory SQLite with the same table shapes a PostgreSQL + TimescaleDB design would use (composite primary key leading with tenant, hourly rollup table, dead-letter table). This is a stand-in: no Kubernetes, Helm, Kafka or MQTT here, and ingested readings are not folded back into the rollups. The raw-versus-rollup plan, the tenant-first keys and the scoped data-access layer are what carry over.
- OpenAPI is served at `/openapi.json`. Tools are described with JSON-schema inputs, the shape tool-calling models and MCP servers use.
- Tests: `pip install -e .[dev] && pytest -q` (isolation, version compatibility, plan choice, ingest contract, tool refusal, router, numeric guard).
