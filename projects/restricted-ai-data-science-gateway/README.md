# restricted-ai-data-science-gateway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Data science teams want AI help in their notebooks and apps, but some are not allowed to use it, and others may only share part of their data. This is a small gateway for a self-hosted data science platform. Each workspace has a policy: **AI off**, **schema only** (column names and types, no values) or **masked sample** (a few rows with every sensitive column masked). Every request goes through the gateway, which applies the policy, shows exactly what would leave, checks it for sensitive values and writes an audit line.

**Live:** https://restricted-ai-data-science-gateway-demo.tanglement.dev (invented data, no sign-in)

## Try it in three minutes

1. The page opens on **Clinical research**, where AI is off. Press **Ask**: the request is refused, nothing is sent, and the audit log records zero bytes.
2. Select **Operations analytics** (schema only) and ask again. The panel shows the exact prompt: column names and types, no values. Switch between R and Python to get a draft in either.
3. Select **Growth experiments** (masked sample). Names, patient ids and emails show as `<masked>`; the ordinary columns come through.
4. Change the policy in the drop-down for any workspace and ask again. The next request follows the new policy at once.

## Why it is built this way

- **Policy before prompt.** The decision is made first; a workspace with AI off never builds a prompt.
- **Show what leaves.** The user sees the exact outbound text and its hash, so "restricted from using AI" is something they can check.
- **Check the output of the masking, not the masking code.** The gateway searches the finished prompt for every sensitive value in the dataset and blocks the request if one is there.
- **The assistant is optional and replaceable.** Without a model endpoint a scripted stand-in drafts the code; the page labels who drafted it.

## Technical details

- Go 1.22, standard library only, one static binary in a distroless non-root image. The page is embedded in the binary.
- Run: `go run ./cmd/gateway`, then open http://localhost:8080. Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to use a live model.
- Test: `go test ./...`. Eval gate: `go run ./cmd/gateway eval` runs every policy against every dataset and requires zero sensitive values in the prompt or the draft.
- API: `GET /api/workspaces`, `PUT /api/workspaces/{id}/mode`, `POST /api/assist`, `GET /api/audit`, `GET /health`. State is in memory; the audit log keeps the last 200 entries.
- The drafts are R (dplyr) and Python (pandas) snippets grouped by the first non-sensitive text column.
- Limits: sensitive columns are tagged by hand in the dataset definition, not detected; the stand-in is not a model.
