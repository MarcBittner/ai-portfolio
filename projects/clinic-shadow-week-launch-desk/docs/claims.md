# What was run for the strong sentences and numbers in the README

- "Its rule sheet says Dr. Lin sees children up to 15 for a well child visit, but staff booked five who are 16 or 17." | src/launchdesk/data/rules.csv:7 | counted in calls.csv without the app: calls 1071, 1097, 1153, 1196 and 1200
- "Harbor becomes Go, and the headline says 3 of 6." | tests/test_api.py:28 | pytest, and pressed in Chromium at 1360 and 390 px, also with a double click
- "Staff wrote "awv" nine times and the assistant does not know the word." | src/launchdesk/data/words.csv:7 | counted in calls.csv without the app: 9 calls
- "Calls left to staff fall from 10 to 1." | src/launchdesk/replay.py:429 | pressed in Chromium; by hand: 9 "awv" calls and 1 follow-up for a new patient
- "It works, but it also stops three ordinary calls." | tests/test_api.py:37 | pytest; by hand: calls 1108, 1118 and 1188 say "light bleeding"
- "The clinic had only 20 calls, so the message asks for 3 more working days and names Monday, March 22." | tests/test_api.py:67 | pytest; by hand: 20 calls in 5 days is 4 a day, 10 are missing, so 3 days
- "One missed nurse line call holds a clinic. The limit is zero and has no setting." | src/launchdesk/replay.py:433 | pytest, and searched the settings for a way to change it: there is none
- "A new phrase needs typed initials, which the app cannot verify." | tests/test_replay.py:110 | pytest; an empty field is refused, "x" is accepted
- "An answer is tested before it counts. Each answer replays the whole week, and the screen lists the clinics whose numbers change." | src/launchdesk/replay.py:296 | pytest, and read in Chromium after each answer
- "With 40 booked calls and no wrong provider, the true share could still be about 7%." | tests/test_replay.py:161 | by hand: 1 - 0.05^(1/40) = 7.2%; the page shows 7.2% for Riverside
- "Size: up to 2,000 calls, 100 open questions and 3 MB a request." | src/launchdesk/main.py:16 | pytest; 90 MB was sent to the container at 128 MB of memory: refused, still running
