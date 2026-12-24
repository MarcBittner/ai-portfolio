# Claims

- "Single calls send real packets." | src/main/java/demo/voice/CallerSimulator.java:60 | live: one-way call showed 100 sent, 0 received one way
- "The database picks the agent." | src/main/resources/schema.sql:45 | live: burst answered three and rejected nine; gradle test passed
- "The busy flag sits on the agent row." | src/main/resources/schema.sql:35 | read
- "The finding is rules, not a model." | src/main/java/demo/voice/Diagnosis.java:7 | live: three findings shown
- "In that burst, three billing calls are answered and nine are rejected." | src/main/java/demo/voice/CallerSimulator.java:50 | live: burst, nine rejected
- "**RTP:** a single call has 100 slots of 20 ms each way in G.711, and injected faults withhold some packets." | src/main/java/demo/voice/CallerSimulator.java:24 | live: table showed 100 sent

## Not run

- `gradle bootRun`: `gradle test bootJar` passed here and the jar served /health and a one-way call against PostgreSQL 16.

## Pictures

pending

## Unsure

none
