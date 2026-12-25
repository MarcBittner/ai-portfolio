# Claims checked

- "The model changes no number and no verdict." | src/main/java/psw/Triage.java:62 | read Triage.java and Llm.java; the model output is returned beside the report
- "The summary's citations are checked against the scored findings." | src/main/java/psw/Llm.java:28 | gradle test
- "The score is more than the tool's severity." | src/main/java/psw/Triage.java:102 | opened why this score on a local run
- "An expired waiver no longer unblocks a finding." | src/main/java/psw/Triage.java:141 | sample run: one active, one marked expired
- "Press **Load sample CI run**, then **Run gate**. The sample's 17 raw findings become 14." | src/main/java/psw/Api.java:39 | POST /api/run of the sample: raw 17, deduped 14
- "An unknown id written like F-99 or CVE-1999-0001 rejects the text." | src/main/java/psw/Llm.java:28 | second reader on a local run with a stub gateway

## Not run

The Try it steps were run on a local copy (gradle:8.10-jdk21 container). No live address answers. No Docker image was built.

## Pictures

pending

## Unsure

none
