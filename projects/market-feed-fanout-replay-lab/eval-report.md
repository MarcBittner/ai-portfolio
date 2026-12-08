# Eval report

No model is called. The rule reader is the offline floor; the model path is judged live and labelled by tier.

## Question reading (rule reader)

| class | correct |
|---|---|
| direct | 8/8 |
| refusal | 4/4 |
| paraphrase | 3/3 |

A paraphrase counts as correct when the rules decline, so the model path gets to try it.

## Data-fault detectors

| fault | injected | found | hit | false alarms |
|---|---|---|---|---|
| crossed_quote | 1 | 1 | 1 | 0 |
| duplicate_seq | 1 | 1 | 1 | 0 |
| out_of_order_time | 1 | 1 | 1 | 0 |
| price_spike | 1 | 1 | 1 | 0 |
| silent_symbol | 1 | 1 | 1 | 0 |

Regression gate: PASS
