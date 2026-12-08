# ai-portfolio — Working Rules

## Standing rules

- Monorepo: portfolio-level spec and plan live in `docs/spec/`; each project is
  self-contained under `projects/<name>/` with its own `docs/spec/spec.md` and
  `development-plan.md`.
- Work against the active project's development plan and update its checkboxes,
  and the portfolio plan, as tasks complete.
- Commit style: `(task) description`, one coherent unit per commit.
- Before every commit, scan the staged diff for secret-shaped strings (key
  prefixes, connection strings with credentials, private-key blocks). Refuse to
  commit on a hit.
- Synthetic, fictional data only. No personal data, no scraped content.
- The offline path (mock LLM, hash embedder, in-memory store) is first-class:
  every feature must work without a `.env`.
- Local-only files (credentials, session transcripts, keys) live in
  `docs/spec/untracked/` (gitignored). Never commit them.

## Run

Each project: `cd projects/<name> && ./run.sh setup && ./run.sh demo && ./run.sh test`.
Deployed contract check: `./run.sh smoke --url <live-url>`.

## Deploy

- Demos run on Render free instances. Blueprint-managed services are in
  `render.yaml`; the rest are managed through the Render API.
- Live URLs are listed in `scripts/live-urls.json`.
- After any deploy, run `python3 scripts/postdeploy-check.py` and follow
  `docs/POSTDEPLOY-CHECKLIST.md`.
- Free instances sleep after about 15 minutes idle; the first request can take
  about 15 s.
- persona-twin also has Kubernetes manifests and an Argo CD Application under
  `projects/persona-twin/deploy/` for local cluster use.
