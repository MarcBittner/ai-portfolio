# Claims behind the README

Numbers not found literally in the code, tests or data:

- 201 | src/main/kotlin/booking/Api.kt, HttpStatus.CREATED

Counted in the code: seven members have the 5 credits Sunrise Yoga costs (Seed.kt); "twice a second" is the 500 ms `fixedDelay` in Outbox.kt.

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with Java 21.0.13 and Gradle 8.10.2.

- The repeat of an update after a crash between sending and recording was read in Outbox.kt `deliver`, not caused.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 4, after.webp in step 5.

## Unsure

Nothing.
