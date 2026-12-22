# benefits-line-flow-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://benefits-line-flow-desk-demo.tanglement.dev

![nine test calls, three failing, with publishing blocked](docs/screenshot.png)

People call a state agency to ask where their unemployment payment is. One wrong branch in the phone menu can hang up on them. This demo runs test calls through an Amazon Connect contact flow before it goes live, and shows what the agent sees when a call reaches a person. All callers, claims and agents are invented.

## Try it

1. Press **Run 9 test calls**. Three fail: a Spanish caller lands in the English queue, and two callers are cut off when the claims system is slow or down. **Publish version 8** stays disabled.
2. Under **Branches you can rewire**, set **If the Lambda fails or times out, go to** to **Check caller language**, and **If the caller chose Spanish, go to** to **Set queue: Claims Español**.
3. Press **Run 9 test calls** again. It reads **All 9 test calls pass.** Press **Publish version 8**.
4. Open **Phone and agent desktop** and press **Call**. The caller hears why the payment is held, and the agent desktop shows the claim and the hold reason **identity document missing**. Press **Documents requested**.
5. Open **Reports**. The queue report counts the call and its contact record shows your wrap-up.

**Reset demo** starts again. **Roll back to version 7** is on the first screen after publishing.

## Why it is built this way

- The flow is real Amazon Connect flow language JSON, and the screen runs that same JSON. What is tested is what would be deployed.
- Publishing is refused by the server while any test call fails. The disabled button is only a convenience.
- The claim lookup times out after 3 seconds, tries once more, then fails on purpose so the flow's error branch decides where the caller goes.
- One CloudFormation template takes the stage and Lambda ARN as parameters, so dev, test and production get the same flow.

## Technical details

- TypeScript on Node 22. A Lambda handler typed with the Connect contact flow event, a small HTTP server and a React screen.
- `src/flow.ts` holds the flows, `src/engine.ts` runs a call and `src/lambda.ts` looks up the claim.
- Tests (`node:test`) cover branch targets, the nine calls, the publish gate and rollback, the timeout retry, routing priority and the template.
- Not included: a connection to an AWS account or a phone number. The engine covers only the block types these flows use. Queue, hours and instance ARNs are placeholders to fill before a real import. Amazon Lex, Contact Lens and sign-in are not built. Data resets on restart and visitors share it.

```sh
docker build -t benefits-line-flow-desk . && docker run -p 8080:8080 benefits-line-flow-desk
```
