# Claims behind the README

Numbers not found literally in the code, tests or data:

- 201 | src/main/kotlin/booking/Api.kt, HttpStatus.CREATED

Counted in the code: seven members have the 5 credits Sunrise Yoga costs (Seed.kt); "twice a second" is the 500 ms `fixedDelay` in Outbox.kt.

## Corrected sentences

- "It returns the same booking with its status now, which may have changed since the first answer." | src/main/kotlin/booking/BookingService.kt:70-79 | on the live address one key answered WAITLISTED, then BOOKED for the same booking after two cancellations
- "A restart or **Reset sample data** drops updates that are still waiting." | src/main/kotlin/booking/Seed.kt:19, 24 | reset: one update was waiting with the studio down, none after the reset, and the studio had received nothing. Restart: read in the code, not caused
- "A refused booking or cancellation carries a `code`, such as `KEY_REUSED`. A body or id that cannot be read gets a 400 without one." | src/main/kotlin/booking/Api.kt, `Errors` | sent a reused key, an unknown member and an unknown booking (each had a code), then a broken body and the id `abc` (400, no code)
- "The list of waiting updates is in memory, so it does not survive a stop." | src/main/resources/application.properties:1 | read in the code: `jdbc:h2:mem`

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with Java 21.0.13 and Gradle 8.10.2.

- The loss of waiting updates at a restart was read in application.properties and Seed.kt, not caused.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 4, after.webp in step 5.

## Unsure

Nothing.
