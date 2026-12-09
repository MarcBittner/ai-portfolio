# sealed-code-vuln-hunter

A service that looks for exploitable bugs in someone's source code, proves each one by running it, and
hands back only the proven ones with a fix. The code it is given stays encrypted and every access is logged.

A language model writes the attack. It does not get to say whether the attack worked: the function is run
with that input inside a sandbox, and a check on what actually happened decides. A suspicion that does not
reproduce is dropped as noise.

## Try it (about 3 minutes)

1. **Run hunt.** Eight sample functions are examined. Open a confirmed one: the input, what it touched, the
   fix, and the same attack replayed against the fixed code. Open a dismissed one to see what was ruled out.
2. **Build report**, verify the signature, then verify a copy with one byte changed.
3. Try to read the source as an operator, rotate the master key, show the audit log, edit a copy of it.
   Then destroy the job key.
4. **Attack it yourself** with your own input.
5. **Run air-gapped** for the same hunt with no model call, then **Run eval**.

The sample application and its data are invented. Its file system, database, shell and network are
in-memory stand-ins that record what reaches them, so nothing real can be harmed.

## Why it is built this way

- A scanner that only matches patterns flags all eight functions; three of them are safe. Running the code
  removes those three. The eval shows both numbers.
- The model is useful for finding an input a fixed list would miss, and unreliable for judging. So it
  proposes and code decides. The page says which findings were proved by the model's input and which by the
  built-in list.
- Customers handing over source care about who can read it. The answer here is visible: one job, one key,
  one capability, and a log that shows when it was edited.
- It still works with no model at all, which is what a disconnected site needs.

## Limits

It hunts only in the bundled sample, not in uploaded code: running a stranger's code needs a real isolation
boundary (a microVM per job), which this demo does not have. The key ring stands in for a cloud KMS and lives
in memory, so jobs and signing keys reset on restart. The fixes are written ahead of time and checked by
replay; the model does not write them.

## Technical details

- Go, standard library only. One static binary in a distroless, non-root image.
- `internal/target`: the sample functions, embedded as source and compiled from the same files; sinks and
  the per-class proof checks.
- `internal/hunt`: static triage names a suspected class, the model proposes an input, the sandbox proves it,
  a payload list is the fallback. The eval measures that offline path.
- `internal/vault`: AES-256-GCM envelope encryption, job id and file name bound as associated data,
  versioned master keys, rewrap on rotation, crypto-shredding.
- `internal/audit`: SHA-256 hash chain.
- `internal/report`: OSV 1.6 records, deduplicated by class, location and normalised code; Ed25519 signature.
- Environment: `PORT`; `LLM_GATEWAY_URL` (any OpenAI-compatible endpoint; unset means air-gapped);
  `LLM_MODEL` (only for endpoints that require a model name).

```sh
go test ./...
go run ./cmd/hunter eval
go run ./cmd/hunter
```
