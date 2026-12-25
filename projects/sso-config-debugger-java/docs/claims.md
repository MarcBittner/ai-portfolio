# Claims

- "Rules are plain code, so the same settings give the same report." | src/main/java/idp/Check.java:28 | local run of the three samples; no outbound client in the source
- "Sign-in addresses are compared character for character." | src/main/java/idp/Check.java:42 | live address, Customer 1 and 2; {"oidc":{}} on a local run passed the issuer check
- "Problems that block sign-in or weaken it are ranked apart." | src/main/java/idp/Check.java:37 | three samples: BROKEN, BROKEN, HEALTHY
- "A signature or certificate is read from the fields, not verified." | src/main/java/idp/Check.java:96 | code read
- "Only the sections you send are checked." | src/main/java/idp/Check.java:32 | {} gave 400; {"oidc":"x"} gave 500 on a local run

## Not run

- The Docker image was not built.
- `gradle bootRun` was not run; `gradle test bootJar` and the built jar were.

## Pictures

Pending.

## Unsure

Nothing.
