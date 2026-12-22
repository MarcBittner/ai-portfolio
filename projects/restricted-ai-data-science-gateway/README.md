# restricted-ai-data-science-gateway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://restricted-ai-data-science-gateway-demo.tanglement.dev

![the exact masked prompt that left a workspace and the drafted R code](docs/screenshot.png)

Data science teams want AI help, but some are not allowed to use it and others may share only part of their data. This demo is one gateway that applies each workspace's rule, shows exactly what would leave, checks it for private values and keeps a log. All datasets are invented.

## Try it
1. **Clinical research** is selected and AI is off. Press **Ask**: the request is refused and the **Audit log** records 0 bytes.
2. Click **Operations analytics** and press **Ask**. **What left this workspace** holds column names and types, no values. Choose **Python** and ask again for Python code.
3. Click **Growth experiments** and press **Ask**. Sample rows appear, with names and patient ids shown as `<masked>`.
4. In **Policy** choose **AI off** and press **Ask**: now this workspace is refused too. Set it back to **Masked sample**.

## Why it is built this way
- The policy is decided first. A workspace with AI off never builds a prompt.
- The user sees the exact outbound text and its hash, so a restriction is something they can check.
- The finished prompt is searched for every private value in the dataset and blocked if one is there, so a masking mistake cannot leak.
- The assistant is replaceable. With no model, a scripted stand-in drafts the code and the page says so.

## Technical details
- Go 1.22, standard library only, one static binary in a minimal non-root image with the page embedded.
- `internal/gw` holds the policies, datasets and masking; `cmd/gateway` the server and an evaluation that requires no private value in any prompt or draft.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. State is in memory and shared by all visitors; the log keeps the last 200 entries.
- Tests: `go test ./...` on refusal, masking, leak blocking, policy change and the evaluation, run in CI.
- Not included: detection of private columns (they are tagged by hand), sign-in.

```sh
docker build -t restricted-ai-data-science-gateway . && docker run -p 8080:8080 restricted-ai-data-science-gateway
```
