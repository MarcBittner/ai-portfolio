# Claims

- "**The model proposes a code and code does the money.**" | src/adjudicate.ts:12 | live demo: model proposed EXAM, the price was computed from the plan
- "**The model is asked only about lines the rules could not match.**" | src/llm.ts:37 | live demo: only two held lines got a model note
- "It is rejected if there is none, or if the rules found several matches and it is not one of them." | src/classify.ts:65 | read the code
- "**A code that differs from the rules needs staff confirmation to post.**" | src/server.ts:92 | read the code
- "**Posting the same claim twice spends once.**" | src/ledger.ts:8 | live demo: second Approve and post reported already posted
- "**A rule version must pass a gate.**" | src/eval.ts:51 | npm run eval: v2 blocked, v1 passes
- "It must grant no coverage in error, hold at most 30% of lines and match at least as many as the current one." | src/eval.ts:51 | npm run eval
- "**Grace:** a late payment keeps coverage for 10 days." | src/data.ts:29 | live demo showed grace 10 days

## Pictures

Pending.
