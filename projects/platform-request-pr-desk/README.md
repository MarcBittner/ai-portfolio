# platform-request-pr-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://platform-request-pr-desk-demo.tanglement.dev

![intake queue on the left, a failed pull request check on the right](docs/screenshot.png)

A platform team at a regulated company gets requests all day: access for this team, a storage bucket for that one. It has to decide what is urgent, build each one the same safe way, and later show an auditor who approved what. This desk sorts the queue, writes the Terraform pull request from a standard catalog, stops unsafe requests, and keeps the evidence. The company, people and requests are invented.

## Try it

1. Press **Reset sample data**, then click **REQ-1001** in the **Intake queue**. It is **P1**: the billing team wants to write to production card data.
2. Press **Open pull request**. You see the Terraform that would be added, and the check **Card data is read only** fails.
3. Set **Access level** to *Read only* and press **Open pull request** again. The checks pass and two approvals are needed: **Platform** and **Change board**.
4. Leave the list on *Dana Ortiz* (the requester) and press **Approve**: refused. Choose *Platform: Jordan Reyes*, press **Approve**, then choose *Change board: Robin Shah* and press **Approve**.
5. Press **Merge and record evidence**. A table shows each control and what the record proves. **Download evidence (JSON)** saves it.

To start from a ticket, press **Read ticket** under **New request**, check the fields it filled, and press **Add to queue**.

## Why it is built this way

- A request can only become a call to a catalog module. There is no free text in the Terraform, so review is about the values, not the code.
- Priority and route follow written rules and the screen says why, so triage does not depend on who is on duty.
- The server refuses a merge without the right approvals and refuses self-approval. The buttons are only a convenience.
- Each evidence record carries the hash of the one before it, so a later edit shows up as a broken chain.

## Technical details

- Python 3.11, FastAPI (`/docs`). One plain HTML page, no build step.
- Terraform modules in `terraform/modules`: storage and team access for AWS, Azure and GCP, and an AWS container service with a Datadog error monitor. Every module requires the owner, cost centre, data class and change id tags.
- Ticket reading uses keyword rules. With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint a model reads it instead, only catalog values are accepted, and the screen says which one read it.
- Tests (pytest): triage order, a failed then passing check, approval rules, the evidence chain, and that every generated module call passes the variables its module declares.
- Not included: sign-in, real pull requests or `terraform apply`, a ticket system connection. The control names say which audit area a record relates to; they are not a compliance certification. Data is in memory, shared by visitors and reset on restart.

```sh
docker build -t platform-request-pr-desk . && docker run -p 8080:8080 platform-request-pr-desk
```
