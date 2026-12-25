# Claims

- "The old rules stay as the baseline." | src/main/java/desk/LegacyRules.java:8 | read; resolve() never touches it
- "The server holds back the cutover." | src/main/java/desk/DeskService.java:87 | walked on live: refused with 3 open
- "A resolution has to match the written policy." | src/main/java/desk/DeskService.java:73 | mvn verify, 4 passed
- "The application and its event are saved in one transaction." | src/main/java/desk/DeskService.java:95 | read; walked parked and replayed on live
- "The database is in memory, so a restart loses both." | src/main/resources/application.properties:2 | read
- "Rollback is a button, not a release." | src/main/java/desk/DeskService.java:87 | walked Roll back to legacy on live

- "Applications sent one at a time are refused once the sample holds 60, and the events table shows the latest eight." | src/main/java/desk/DeskService.java:96 | second reader: the 61st was refused

- "The web service refuses a rating of 101, 16 dependents or an income of 1,000,001, and limits the length of a name and a reason." | src/main/java/desk/Facts.java:6 | second reader sent 101, 16 and 1,000,001: refused

## Not run
- java was run from the maven image, not a local install.

## Pictures
pending

## Unsure
