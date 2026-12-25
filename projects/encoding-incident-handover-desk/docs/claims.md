# Claims

- "The calls come from written rules." | src/main/java/desk/Triage.java:34 | bash ci.sh: all checks passed
- "A product fault goes to the engineers." | src/main/java/desk/Triage.java:50 | walked INC-2041 and INC-2042
- "An unknown code depends on the account." | src/main/java/desk/Triage.java:53 | ci.sh checks for enterprise escalate and growth watch
- "A customer mistake can still be escalated." | src/main/java/desk/Triage.java:59 | submitted S3_ACCESS_DENIED (escalate) and INPUT_NO_MOOV (resolve)
- "The note reuses the queue's decisions." | src/main/java/desk/Report.java:24 | read the note after an S3 submit: INC-2043 stayed in the waiting group with an escalate line
- "A broken source file is left out of the second rule." | src/main/java/desk/Triage.java:59 | INPUT_NO_MOOV on two accounts was resolved

## Not run
- java was run from the eclipse-temurin 21 image, not a local install.

## Pictures
pending

## Unsure
