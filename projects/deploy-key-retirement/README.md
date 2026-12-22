# deploy-key-retirement

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://deploy-key-retirement-demo.tanglement.dev

![three release pipelines, the stored keys of one, and the narrow role that replaces them](docs/screenshot.png)

A real estate transaction platform ships its software with automated pipelines. Those pipelines often sign in to the cloud with a key that was made years ago, never expires and can do almost anything. Whoever copies it gets the closing files. This demo replaces each key with a 15-minute sign-in that only the right job can get, shows that the job still works, and only then deletes the key. All names, pipelines and logs are invented.

## Try it

1. Press **Reset sample data**, then **Try the old key**. The key is accepted from any laptop, 1127 days after it was made.
2. Press **Write least-privilege role**, then **Replay 90 days of calls**. The role came from 30 days of logs, so 7 of 8 calls work: a quarterly database snapshot would break.
3. Set **Audit log window** to **90 days**. Press **Write least-privilege role**, **Replay 90 days of calls** and **Try to break in**. All 8 calls work and 6 of 6 attempts are refused.
4. Press **Delete old key**, then **Try the old key** again. It is refused.
5. Open **Commission statements**, choose 90 days, tick **Trust every repository in the organisation** and repeat the three buttons. Other branches and repositories get in, and **Delete old key** stays disabled.

## Why it is built this way

- The role is written from what the job actually called, not from what someone thinks it needs. A short window looks tighter and breaks rare jobs, so the replay covers the full 90 days.
- The old key can be deleted only after the replay and the break-in attempts both pass. The server enforces it, not the button.
- Pipelines prove who they are with a signed identity token (OpenID Connect), so there is nothing left to store or rotate for cloud sign-in.
- Other passwords move to the cloud's secret store, and the role may read only those entries. Engineers get the Terraform and the pipeline change ready to paste, so the safe way is also the easy way.

## Technical details

- Go 1.22, standard library only, one static binary serving a small JSON API and a plain JavaScript page.
- Identity tokens are really signed (RS256) and checked for signature, issuer, audience, expiry and subject. The policy check supports the `*` wildcard.
- Output: Terraform for AWS (role, trust conditions, policy, Secrets Manager) and GCP (workload identity pool, custom roles, Secret Manager), plus the GitHub Actions change.
- Tests cover the short-window break, the wildcard trust, refusal to delete without proof, forged and wrong-audience tokens, and the HTTP errors.
- Not included: no real cloud account is called. The token issuer stands in for GitHub, audit logs are sample data, no language model is used, and the Terraform is not applied or validated against a provider. Each visitor's progress is held in memory and lost on restart.

```sh
docker build -t deploy-key-retirement . && docker run -p 8080:8080 deploy-key-retirement
```
