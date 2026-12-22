# Runbook for this service

## Run
```sh
docker build -t leeway .
docker run -p 8080:8080 -e ANTHROPIC_API_KEY=... leeway
```
The key is optional. Without it "ask the expert" uses stored answers.

## Command line
`leeway ingest|learn|build|gate|report|serve|mcp -c adapters/dmhc.yaml`

`leeway gate --baseline rules.lock` exits 1 when a kind approved without a person (by an AI rule, or with no AI needed) changes verdict or falls under the target.

`check_case` sends a case to a person when an answer is missing, unknown or misspelled, or a key it does not know is sent.

## Settings
| Variable | Default |
|---|---|
| `ANTHROPIC_API_KEY` | none |
| `LEEWAY_PROVIDER` / `LEEWAY_MODEL` | `anthropic` / `claude-opus-5-6` |
| `LEEWAY_CALLS_PER_DAY` / `LEEWAY_CALLS_PER_VISITOR_HOUR` | 60 / 10 |

## When something is wrong
| Sign | Meaning | Do |
|---|---|---|
| Build stops on "checksum does not match" | The publisher changed the file | Look at the change, update the checksum, rebuild, read the new map before shipping |
| "Stored answer" shown for every question | No key, cap reached or provider error; the line says which | Check `/api/budget` and `/health` |
| A visitor's page looks stale | Their own session state | Reset button |

The rule runbook a client gets is generated per build: `/api/files/dmhc/runbook.md`.
