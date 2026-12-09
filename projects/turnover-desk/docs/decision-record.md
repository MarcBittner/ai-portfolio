# Decision record: guest messages to work orders

## Problem
Guests report problems in free text, at any hour. A person reads each one, works out how bad it is and who should go.
What users ask for is "reply faster". What they need is that a gas smell is never in the same queue as a coffee question,
and that nobody pays a vendor for a visit that was not needed.

## Decision
HTTP API -> ingest function -> SQS (dead-letter queue after 3 receives) -> triage function -> DynamoDB.
A model reads the message. Plain code decides urgency, response time, assignee and what needs a person's approval.

| Choice | Why | Cost of the choice | Rejected |
|---|---|---|---|
| Queue between API and triage | Model calls are slow and fail; the guest's message must not | Reply is not synchronous | Calling the model inside the request |
| Lambda | Spiky, low volume, nothing to patch | Cold starts; 15-minute ceiling | A container service running all night |
| DynamoDB, keyed on the sender's message id | A conditional write makes redelivery harmless; no VPC | Ad-hoc reporting needs an export | Postgres: right for ledgers and joins, more to run for one key lookup |
| One function reads and decides, no workflow engine | Two steps do not need one | Revisit when approval gets timeouts and reminders | Step Functions, a durable workflow engine |
| Hazard rules above the model | A missed emergency is the expensive error | Some false pages | Trusting the model's urgency |

## Cut from the first slice
Auto-sending replies, vendor booking, owner billing, photo reading, multi-language.

## Cost
At 3,000 messages a month: API Gateway, Lambda, SQS and DynamoDB together stay under 1 USD. The model is the bill that grows.
These are estimates from list prices, not a measured invoice.

## Revisit when
Duplicate work orders appear for one problem reported twice (message ids differ), or approval waits exceed the response time.

## State of this demo
The live page runs the same triage code with an in-memory queue and table. The CDK stack is synthesised and tested; it has
not been deployed to an AWS account. Monitors are generated as Datadog JSON; none is installed in a Datadog account.
The table keeps work orders only; approval in the demo is not part of the AWS stack yet.
