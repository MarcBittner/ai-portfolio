# Claims behind the README

Numbers not found literally in the code, tests or data:

- 31 | src/main/java/books/Books.java stress with every fix but ONCE; fixed seeds, read from the running app
- 45,000.00 | src/main/java/books/Data.java, G-102 version 2 is 4,500,000 cents
- 60,000.00 | src/main/java/books/Data.java, G-102 version 1 is 6,000,000 cents

## Corrected sentences

- "Three of them check their own rows and pass, yet the four totals disagree." | src/main/java/books/Books.java:37-42 | the live address lists checks for Payments, Finance and Reporting, all passing, with 4 of 5 grants not matching
- "What three of the services check by themselves" | src/main/java/books/Books.java:37-42 | same list
- "awards has no check" | src/main/java/books/Books.java:37-42 | same list; the page says so too
- "It knows four kinds of fault." | src/main/java/books/Api.java:69-94 | read in the code; the live traces of the four broken grants show one each
- "A schedule that is wrong for any other reason would be put down to rounding." | src/main/java/books/Api.java:78-80 | read in the code, not caused: the sample data has no such grant

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with Java 21.0.13, Gradle 8.10.2 and Node 20 (not Node 22).

## Pictures

Taken by me from the live address with headless Chromium: main.webp in step 2, after.webp after step 5.

## Unsure

Nothing.
