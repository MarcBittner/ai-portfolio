# Claims

Run locally (tests in a Gradle and JDK 21 container, probes by HTTP) and on the live address.

- "**The verdict comes from fixed checks.**" | src/main/kotlin/lister/Review.kt:10 | ran both drafts: 5 findings, then none, with and without a model
- "**The model only writes a note.**" | src/main/kotlin/lister/Main.kt:105 | read `review`; live note was labelled and cut mid-word
- "**Without a model the findings stand alone.**" | src/main/kotlin/lister/Llm.kt:30 | local run with no gateway: summary null, "fixed rules only"
- "**Only the two sample changes can be reviewed.**" | src/main/kotlin/lister/Main.kt:97 | read: the body only names a case id
- "Six short notes on how the service is built" | src/main/kotlin/lister/Main.kt:11 | counted the list
- "The result reads 1 created, 2 rejected." | web/main.tsx:180 | live: that line appeared
- "**Scope:** reads of listings and properties filter by the partner of the key." | src/main/kotlin/lister/Service.kt:105 | second partner's key reading listing 1: 404

## Not run

- Two browsers editing one listing: tried as two saves over HTTP instead; the second got 409.
- `gradle run` was run in the container; the npm and copy lines on this machine.

## Pictures

- pending

## Unsure

- None.
