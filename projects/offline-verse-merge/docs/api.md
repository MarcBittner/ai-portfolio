# API reference

All bodies are JSON unless noted. The header `X-Workspace` (letters, digits, hyphens, up to 40) picks a practice copy. Without it you work in the copy named `shared`. A new copy starts at revision 12.

| Request | What it does | Answers |
|---|---|---|
| `POST /api/uploads` | Announces a file: `device`, `base_revision`, `size`, `sha256`. The same file gets the same `id`, with `received` bytes so far. | 200, 413, 422 |
| `PATCH /api/uploads/{id}` | Adds raw bytes at the header `Upload-Offset`. At most 32 KB per piece. | 200, 400 cut off, 409 wrong offset |
| `POST /api/uploads/{id}/commit` | Checks the checksum, merges, returns a receipt. Repeating it returns the same receipt with `repeated: true`. | 200, 409 incomplete, 422 |
| `GET /api/desk` | Everything the screen shows: verses, conflicts, checks, releases. | 200 |
| `POST /api/conflicts/{id}/decision` | `take` is `server`, `incoming` or `text` (with `text`), `revision` is the one you read. | 200, 409 stale or decided, 422 |
| `POST /api/checks` | Marks `verses` of `revision` as checked. | 200, 409 stale, 422 |
| `POST /api/releases` | Freezes `revision`. The same text gives the same release. | 201, 200, 409, 422 not ready |
| `GET /api/releases/{n}/usfm` | The released file. | 200, 404 |
| `GET /api/revisions/{n}/usfm` | Any revision as USFM. | 200, 422 |
| `POST /api/merge` | Merges `base`, `server` and `incoming` with optional `decisions` by label. Stores nothing. | 200, 413, 422 |
| `POST /api/reset` | Starts the practice copy again. | 200 |

A refusal is always `{"error": {"code", "message", "details"}}`. After `wrong_offset` or `incomplete`, `details.received` says where to go on.

## A cut upload, by hand

Needs `curl`, `jq` and a server on port 8080.

```bash
api=http://localhost:8080/api; w="X-Workspace: walk"
curl -s -H "$w" $api/desk | jq -j '.devices[1].text' > tablet.usfm
size=$(wc -c < tablet.usfm | tr -d ' '); sum=$(sha256sum tablet.usfm | cut -d' ' -f1)
announce() { curl -s -H "$w" $api/uploads -d "{\"device\":\"tablet\",\"base_revision\":12,\"size\":$size,\"sha256\":\"$sum\"}"; }

id=$(announce | jq -r .id)
head -c 1000 tablet.usfm | curl -s -X PATCH -H "$w" -H 'Upload-Offset: 0' --data-binary @- $api/uploads/$id | jq .received
curl -s -X POST -H "$w" $api/uploads/$id/commit | jq .error        # incomplete, nothing merged
from=$(announce | jq .received)                                    # 1000
tail -c +$((from + 1)) tablet.usfm | curl -s -X PATCH -H "$w" -H "Upload-Offset: $from" --data-binary @- $api/uploads/$id | jq .received
curl -s -X POST -H "$w" $api/uploads/$id/commit | jq '{revision, taken, kept_because_missing, repeated}'
curl -s -X POST -H "$w" $api/uploads/$id/commit | jq '{revision, repeated}'   # same receipt
```
