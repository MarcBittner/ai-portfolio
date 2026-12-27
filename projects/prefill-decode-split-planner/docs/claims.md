# What stands behind the README

- "The answer is to split: 6 prefill and 2 decode servers." | web/src/setup.ts:26 | the page after Reset sample data: "Split them: 6 prefill and 2 decode servers", 34% more over the middle of three traces
- "Its KV cache is more than four times larger per token." | web/src/model.test.ts:12 | `npm test`: 80 layers x 2 x 8 heads x 128 x 2 bytes against 61 layers x 576 x 2 bytes
- "Most prompt and answer lengths now speak against a split." | web/src/GainMap.tsx:33 | Draw the map with Llama-3.3-70B at 25 Gbit/s: the split gains 10% or more in 1 of 35 cases
- "The same comparison for 35 prompt and answer lengths" | web/src/setup.ts:97 | seven prompt lengths times five answer lengths, counted on the page
- "Two kinds of servers are more work to run, so the split must win by your margin on every trace." | web/src/simulate.test.ts:102 | `npm test`: gains of 20%, 30% and 5% with a margin of 10% keep the servers together
