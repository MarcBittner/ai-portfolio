# Launch compliance review desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://launch-compliance-review-desk-demo.tanglement.dev

![launch requirements screen](docs/screenshot.png)

A Legal and Compliance team is asked to clear new products quickly. For each one it has to find the policy that applies, spot what is missing, chase the owners and sign off with a record. This desk lists each launch's requirements with the policy section behind them, tracks the fixes, answers questions from the policy files, and measures how often those answers are right. The firm, products and policies are invented.

## Try it

1. Open the page. **Stablecoin rewards account** is marked *blocked*. Press **Sign off launch**: it is refused, with 5 open actions and 6 unreviewed findings.
2. In row **R2**, press **Read the section** under MKT 1.1. Type what was fixed in **What was done**, press **Close action**, then press **Accept**. The card now shows 4 open actions and 5 to review.
3. Press **Ask the policy files**, then **Which amount triggers information collection for transfers to a self-hosted wallet?** The answer quotes AML 3.2 and follows its reference to AML 3.1.
4. Press **What is the capital requirement for a licensed custodian?** The files do not cover it, so the desk says **Not answered**.
5. Press **Benchmark**, then **Run benchmark**. Three search setups are scored on 28 questions, and the questions still failing are listed.

## Why it is built this way

- Answers are quoted from the policy files. A language model can draft a plainer one, and code rejects any sentence that cites no retrieved section, states a number that section lacks, or is mostly not in it.
- Code compares each launch fact with its rule, so a finding can be traced. A reviewer accepts it or overrides it with a reason, and nothing is signed off while an action is open.
- The search checks its own evidence. When it is weak, it retries in the policy's words. When a section points to another, it reads that one too.
- The benchmark reports each kind of question separately, because a good total can hide a kind that always fails.

## Technical details

- Python 3.11 and FastAPI (`/docs`), plain JavaScript front end.
- One chunk per policy section. BM25 keyword search and embedding search (`potion-base-8M`, a small static model) are fused by rank, then reordered by question coverage, similarity and title match. This reranker is a formula, not a trained cross-encoder.
- The evidence thresholds and the list of everyday words used for rewriting were chosen while looking at the 28 benchmark questions. The score therefore says little about new questions.
- Quoted answers cannot be ungrounded, so the benchmark does not score groundedness. It scores retrieval, citation, the expected fact, declining, and search time.
- The audit trail is hash chained. Confirmed answers are remembered and shown when the same question returns.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it is down, only the draft button is affected.
- Tests (pytest, run in CI) cover retrieval, cross references, declining, sign-off rules, the audit chain and the draft check.
- Not included: sign-in, a database (data is in memory, shared by visitors and reset on restart), PDF or image parsing, multiple agents.

```sh
docker build -t launch-compliance-review-desk . && docker run -p 8080:8080 launch-compliance-review-desk
```
