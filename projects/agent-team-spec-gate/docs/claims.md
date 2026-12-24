# Claims

- "A vague ticket stops before any agent." | src/pipeline.ts:37 | live demo: third ticket refused with 6 errors
- "A claim is not taken as proof." | src/pipeline.ts:47 | live demo: false claims c1, c2, c3 in round 1
- "Retries are bounded." | src/pipeline.ts:18 | live demo: assignment-agent held after round 2
- "A worker gets 2 rounds." | src/pipeline.ts:18 | read MAX_ROUNDS; live demo
- "Assignment does not use chance." | src/ab.ts:9 | live demo: same user twice gave annual-nudge
- "The split is checked before the verdict." | src/ab.ts:84 | read simulate: the verdict tests sampleRatioOk first
- "Scripted workers that each claim their criteria pass" | src/pipeline.ts:45 | read

## Not run

- The Docker image.

## Pictures

pending

## Unsure

none
