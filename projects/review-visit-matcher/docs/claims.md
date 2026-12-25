# Claims

Tests (6 JUnit, 3 Python) run in a JDK 21 container with PostgreSQL 16; the Try it steps on the live address.

- "**A stored review is not added twice.**" | src/main/java/matcher/Sync.java:109 | live: second pull read 0 new, 9 already had
- "**A saved review and its matching job are written together.**" | src/main/java/matcher/Sync.java:57 | read: both statements run inside the page transaction
- "**Each score shows its reasons.**" | src/main/java/matcher/Matcher.java:47 | live: reasons listed under each suggestion
- "**A close call goes to a person.**" | src/main/java/matcher/Matcher.java:40 | two equal scores for M. Torres stayed waiting
- "**A person's answer is kept.**" | src/main/java/matcher/Worker.java:66 | read
- "Up to 3 suggestions at 0.35 or more are kept." | src/main/java/matcher/Matcher.java:37 | read
- "The line under the buttons reads "15 new, 1 changed, 1 already had, 1 set aside, 4 retries"." | src/main/resources/static/index.html:114 | live

## Not run

- `docker run` of the database was done with the same image on a private network, not on port 5432. Gradle ran in a container.

## Pictures

- pending

## Unsure

- The dead state after 5 failures is read from the code.
