# metered-llm-queue-slice

A small, complete slice of a consumer AI feature on AWS: a request comes in, waits in a queue, a worker answers it
with a language model, and every answer is checked and priced. The example is a made-up family learning app.

Live: https://metered-llm-queue-slice.demo.tanglement.ai

## Try it (about three minutes)
1. **Grounded answer**: the reply cites the activity it came from, and the page shows tokens and cost.
2. **Prompt injection**: stopped before the queue, so no model is called.
3. **Out of scope**: nothing to ground an answer on, so it declines and costs nothing.
4. **Needs approval**: the model's proposed reminder waits for you.
5. **Primary model down** and **Worker crash**: retries, a second model, and a dead-letter queue.
6. **Run gate**, then run it with two filter rules removed and watch it fail.
7. Open the architecture assessment and the Terraform module.

## Why it is built this way
- The model call is behind a queue, so a traffic spike lengthens the queue instead of the bill.
- Code decides what is blocked, cited, approved and charged. The model only writes the reply.
- The gate needs no model, so it can run on every change.
- What is missing is written down in [docs/ASSESSMENT.md](docs/ASSESSMENT.md) with a phased plan.

## Run it
    ./run.sh setup && ./run.sh serve    # http://127.0.0.1:8032
    ./run.sh test && ./run.sh eval

## Technical details
| Piece | Where |
|---|---|
| Admit, queue, work, meter, approve | `src/llmslice/service.py` |
| Injection rules, PII redaction, citation check | `src/llmslice/guard.py` |
| Routing, retries, price table | `src/llmslice/router.py` |
| Lambda handlers (Bedrock Converse) | `src/llmslice/aws.py` |
| API Gateway, Lambda, SQS and DLQ, DynamoDB, scoped IAM, alarms | `infra/terraform/main.tf` |
| Regression gate | `src/llmslice/evaluate.py` |

- The hosted demo uses an in-memory queue and an OpenAI-compatible model gateway (`LLM_GATEWAY_URL`). With no model
  available it answers from a fixed template and says so.
- Route names such as `small-hosted` decide the price charged to a request. In the hosted demo both are served by the
  same gateway; the page shows which tier actually answered.
- The Terraform passes `terraform validate`. It has not been applied to an AWS account.
- The gate cases are hand-written alongside the rules, so 100% means "nothing regressed", not "attacks cannot get through".
- State is in memory and resets on restart.
