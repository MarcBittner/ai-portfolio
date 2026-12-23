# engineering-data-thread

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://engineering-data-thread-demo.tanglement.dev

![requirements, their status and the version thread](docs/screenshot.png)

A team building a wing works with several outside organisations. A requirement says how far the tip may bend, a supplier owns the design model, and a partner runs the simulation. When the model changes, last month's result no longer proves anything, and it is easy to miss. This demo keeps every version linked to the versions it was built on, shows which requirements are still proven, and checks what an AI agent says against that record. All data is invented.

## Try it

1. Press **Reset sample data**. REQ-1, REQ-2 and REQ-4 show **Verified** and REQ-3 shows **No evidence**. Click **REQ-1 Wing tip deflection under gust load** to see its thread.
2. Under **Publish new version**, leave **Item** on `MOD-1`, type `3.2` in **Value** and press **Publish**. Three requirements turn **Stale evidence**.
3. Press **Check claim** with `REQ-1 is verified by SIM-1` in the box. The answer is **Stale** and names the model version that was replaced.
4. Set **Item** to `SIM-1`, type `11.1` in **Value** and press **Publish**. REQ-1 is **Verified** again.
5. Set **Viewing as** to `Outside partner (public)`. Restricted and controlled items are withheld. Press **Verify audit log**.

## Why it is built this way

- Status is calculated from the links, never typed in, so a changed input cannot leave a stale tick behind.
- Each version's hash covers the hashes of its inputs. Editing an old record in the database shows up when the log is verified.
- The register keeps figures, hashes and file addresses. The files stay in the owner's own storage.
- The agent check is plain rules, not a model. A hidden item and an invented one get the same answer, so the check cannot be used to find out what exists.

## Technical details

- Go, `net/http`, PostgreSQL 15 through pgx with parameterised SQL. Lineage is one recursive query.
- One page of HTML and plain JavaScript, embedded in the binary.
- Writes are serialised with a PostgreSQL advisory lock so the hash chain cannot fork.
- Tests: `go test ./...` against a real PostgreSQL covers staleness, lineage, hash and log tampering, claim checks and access levels. CI runs them.
- One Docker image with its own PostgreSQL, or `DATABASE_URL` when set. Data resets on restart and visitors share it.
- Not included: sign-in (the role picker stands in for it), branching and merging, digital signatures, file upload, a graph database.

```sh
docker build -t engineering-data-thread . && docker run -p 8080:8080 engineering-data-thread
```
