# Claims checked for README.md

The app ran from its jar and a browser script did the Try it steps. Requests were also sent straight to the API.

- "Checks stop at the first failure." | src/main/java/guard/Guard.java:51 | Traced chart-update.xml, a program declared as XML: Size and Type entries, then Outcome, no Structure entry.
- "A rule that fails a scenario is refused." | src/main/java/guard/Desk.java:67 | Promoted CODEWORD alone in the page: refused, 2 fail. Sent an empty term list to the API: 409, 2 fail.
- "An identical file is released once." | src/main/java/guard/Desk.java:104 | Sent the clean report twice, then under another name: duplicate. With one more space: released.
- "Blocked terms are plain text matches." | src/main/java/guard/Guard.java:123 | Sent S-O-U-R-C-E as text: released. Lower case source is one of the scenarios and stays held.
- "The server runs nine scenarios on the draft, and seven of them are files that must stay held." | src/main/java/guard/Acceptance.java:22 | Counted 2 release and 7 hold lines.
- "The gate is only as good as those nine: a draft that drops CODEWORD is accepted, because no scenario covers that term." | src/main/java/guard/Acceptance.java:22 | Promoted SOURCE alone with whole words: 200.
- "One file is released and three are held, each with its reason." | src/main/java/guard/Desk.java:37 | Read the four rows after a reset.
- "It is refused, because 2 acceptance scenarios fail." | src/main/java/guard/Desk.java:69 | Read in the page.
- "All 9 scenarios pass." | src/main/resources/static/index.html:63 | Read in the page.
- "Changing the text of an audit entry breaks the chain." | src/main/java/guard/Desk.java:89 | A scratch test replaced the text of the third entry, emptied it, added one space, and changed it to capitals: broken each time.
- "The hashes use no key, so someone who edits an entry and works out the later hashes again is not noticed." | src/main/java/guard/AuditEntry.java:32 | The same test edited two entries and worked the hashes out again, then only the last entry: the chain was reported whole.
- "Nor is cutting off the newest entries, because no copy of the last hash is kept elsewhere." | src/main/java/guard/Desk.java:89 | Removed the last two entries: reported whole. An earlier test that removed the first or a middle entry broke the chain.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built. Dependencies for the Gradle build came through a local mirror of the public repository.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
