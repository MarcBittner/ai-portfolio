# ai-release-engineer-agent

A release-engineering agent for reproducible builds. It reads a service's dependency manifest, its software bill of materials (SBOM), its recorded lockfile and an advisory feed, then says which packages are vulnerable, floating, unsigned or recorded inconsistently, and proposes the smallest set of pin and upgrade changes that clears them. Each change shows its lockfile diff, the provenance of the new version and how many packages would rebuild. Nothing is applied until someone approves it.

**Live:** https://ai-release-engineer-agent.demo.tanglement.ai (a synthetic service with 14 packages, nothing real)

## Try it in three minutes

1. Open the page. The environment is preloaded: 14 packages across Cargo, Nix, PyPI, npm and Terraform. The top row counts five problems, the worst a CVSS 9.1 flaw in a direct dependency. The **Inputs** tab shows the manifest, SBOM and lockfile the agent reads.
2. Press **Analyze**. Five findings appear with the numbers behind them, and five changes are proposed: upgrade a vulnerable direct dependency, upgrade a vulnerable transitive one (6 packages rebuild), pin a floating spec, re-record a lockfile hash that disagrees with the SBOM, and re-fetch an unsigned package from the signed cache.
3. Read a change: the lockfile diff, the lockfile check (version in the registry, signed attestation, reproducible hash) and the blast radius.
4. Press **Apply** on a change straight away. It is refused: nothing is applied without approval. Press **Approve**, then **Apply**. The audit log records both, and the finding disappears.
5. Press **Try upgrade-everything**. It moves every package to its newest version. The gate blocks it: too many packages, major version bumps, and one newest version has no signed attestation. Approve is refused.
6. Open **Release note** and draft it. The table and numbers come from code. A model writes the rationale and risks, and the page says which model answered. A plain template is shown instead if the model's text cites a number, advisory or package the code did not compute.
7. Open **Eval** to see the agent scored against a hand-labelled answer key, with a floor on every row.

## Why it is built this way

- Code decides, the model narrates. Findings, rebuild counts, hashes and the gate are arithmetic and set logic, tested to the digit. The model only drafts prose, and its text is checked before it is shown.
- A change is a proposal. It has a lockfile diff, a provenance check, a blast-radius check, an approval step and an audit entry. The apply step is a simulation.
- Rebuild cost follows how Nix-style builds work: changing a package rebuilds everything that depends on it, directly or not. A pin that changes no content rebuilds nothing.
- The answer key is written by hand from the seeded problems, and it also lists packages that must not be flagged: one already patched, one exactly at the fixed version, one with an advisory for a later release line. Three mutated environments are scored too, so the detectors are tested on more than the one sample.
- The command line is first-class: `python -m releng` prints the same findings and plan for any folder of these documents, and exits 1 when there are findings.

## Run it

```
pip install -e ".[dev]"
pytest -q
python -m releng                       # findings and plan for the bundled sample
python -m releng.evalrun               # offline eval, exits 1 below the floors
uvicorn releng.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the release note uses its deterministic template.

## Technical details

- Python 3.11, FastAPI, a single static page. State is per browser session, in memory, and capped at 200 sessions.
- Inputs are five JSON files in `src/releng/env/`: `manifest.json` (direct dependencies and their specs), `sbom.json` (a CycloneDX-style list with purls, SHA-256 hashes and the dependency graph), `lock.json` (the recorded lockfile: version, hash, source, whether the source is attested), `catalog.json` (versions the registry offers, with source and attestation) and `advisories.json` (synthetic ids, introduced and fixed versions, CVSS).
- Spec forms understood: `=`, `>=`, `^`, `~` and `*`. Anything but `=` is reported as floating, with the version a fresh resolve would pick.
- Detectors (`detect.py`): vulnerable direct dependency, vulnerable transitive dependency, floating spec, lockfile and SBOM hash disagreement, unsigned source. An advisory applies when `introduced <= version < fixed`.
- Fix choice (`planner.py`): the lowest attested version at or above the fixed version; the same package's findings share one change. A hash disagreement is repaired to the reproducible hash, which in this sample is SHA-256 of `name@version`, standing in for a rebuild from source.
- Gate: at most 3 packages changed, at most 60% of the closure disturbed (changed plus rebuilt dependents), no major version bump. The lockfile check separately requires the target version to be in the catalog, attested, and its lock and SBOM hashes to equal the reproducible hash.
- Grounding check (`note.py`): every number in the model's text must appear in the facts given to it, any hyphenated name that starts like a package must be a real package, and "no risk" claims are rejected.
- LLM: the shared gateway's `/v1/chat/completions`, with the visitor's address passed through. Tiers other than a hosted free model are labelled in the page. The gateway's offline tier is treated as no answer.
- Container: non-root, listens on `$PORT`, `GET /health`, 256 MB.
- The package names, advisories and hashes are synthetic. Real use means replacing the five files with a lockfile export, an SBOM from your build and an advisory feed.
