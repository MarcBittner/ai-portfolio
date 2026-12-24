# In your release pipeline

Run the attack against a staging copy with test customers. Never run it against production: it makes sessions, approvals and withdrawals.

## Build the command

In the folder of this project:

```sh
go build -o "$HOME/bin/cpa" ./cmd/cpa
```

## Write the three files

```sh
cpa plan --openapi api.yaml
```

This prints which call feeds which, the calls without a rule, and a rules file to start from. Then write `rules.yaml` and `actors.yaml` with the help of [RULES.md](RULES.md).

## The step in the pipeline

```yaml
- name: Can a child get past the parent?
  env:
    STAGING_KEY: ${{ secrets.STAGING_KEY }}
  run: |
    cpa run --openapi api.yaml --rules rules.yaml --actors actors.yaml \
      --target http://localhost:9000 --budget 60s \
      --build "$GITHUB_SHA" --evidence evidence.json --proofs proofs
- name: Keep the evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: consent-evidence
    path: |
      evidence.json
      proofs
```

| Exit code | Meaning |
|---|---|
| 0 | Nothing found in this budget, and every everyday path works |
| 1 | A rule is broken, an everyday path no longer works, or an earlier proof no longer fits |
| 2 | There is a mistake in one of the files. The message has the line |
| 3 | The target was refused |
| 4 | The target could not be tested. This is not a clean result |

`evidence.json` holds the name of the build, the hash of the rules file and of the API file, the calls that were sent, what was covered and not covered, and every finding with its raw requests and answers. It is a record of what was tried. It does not say that a release is secure, and it is not a certificate.

`proofs/<rule>/` holds a Go test, a curl script and `proof.json` for each finding.

## Keep a fixed hole closed

Put `proof_test.go` into your own repository, or keep `proof.json` and send it again before each search:

```sh
cpa run --openapi api.yaml --rules rules.yaml --actors actors.yaml \
  --target http://localhost:9000 --budget 60s --proof proofs/parent-yes-first/proof.json
```

The build fails if the hole comes back. The Go test takes the address from `CPA_TARGET`:

```sh
CPA_TARGET=http://localhost:9000 go test ./proofs/parent-yes-first/
```

## Which targets are allowed

Loopback and private addresses are allowed. Every other target is refused, unless the target itself serves the token that the command prints, at `/.well-known/cpa-allow`. The address is looked up once, checked, and kept for the whole run. Redirects are not followed.
