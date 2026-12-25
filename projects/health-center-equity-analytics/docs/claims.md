# Claims checked for the README

- "The rates come from code." | src/pipeline.ts:75 | read ask(): the table comes from compute(); local app run with no model
- "The query has a fixed vocabulary." | src/pipeline.ts:60 | npm test: stand-in service returning invalid and junk output
- "The model's summary figures are compared with the results." | src/pipeline.ts:75 | called numbersGrounded: a digit not computed was rejected, "fifty percent" passed
- "A pattern check runs first." | src/query.ts:8 | called guard(): MRN, medical record number and P00012 refused; "Show the A1c for Maria Lopez", "born March 4 1980" and lower case p00012 passed; second readers saw MRN12345, 1984/03/02 and a date followed by a time pass
- "Small groups get no rate." | src/measures.ts:81 | local app: the Unreported group showed size 10 and no rate
- "Takes a question, with four example buttons" | src/pipeline.ts:44 | read index.html: one button per sample; four buttons seen

## Not run

- The model path: no model service was available on this machine and the public demo is down.

## Pictures

Pending. There is no live address to take them from; they need a local run.

## Unsure

Nothing.
