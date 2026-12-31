# Release sign-off desk

The step before software reaches devices at customer sites: find the changes that need a closer look, rehearse the
rollout, approve or reject, and keep a record that shows later edits. All releases, packages, advisories, keys and
robots are made up.

- **Review:** text rules over the diff, new and vulnerable packages, the signing key's state, a CycloneDX SBOM.
- **Rehearsal:** 24 robots in three rings; two-slot or in-place installer; power lost mid-install or a version that
  will not run; rollback, halt and stranded robots.
- **Decision:** open blockers need an exception with owner, reason and end date; a revoked key cannot be waived; an
  approval that would strand a robot is refused. Each record chains to the one before it with an HMAC.

## Limits

- The diff rules are patterns. They miss what they do not name.
- The rehearsal is a small model, not an updater. Device identity and certificate rotation are not modelled.
- The record key is a fixed demo value and the log lives in the visitor's browser. A real one needs a key service,
  signed-in reviewers and append-only storage.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn signoff.main:app --port 8080
