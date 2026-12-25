# Claims checked for the README

- "Week 3 shows a new pale spot on the cornea, and the proposed next step is \"see today\", with the reasons listed." | src/eye_timeline/data.py:30 | the live demo showed redness, spot 4.3% and four reasons.
- "A warm lamp now reads as a redder eye, and the review buttons are off." | src/eye_timeline/vision.py:55 | on the live demo Patient B under v1 showed redness up 8.6 and Confirm was disabled.
- "Five prepared photos, from a healing eye to a blurred one" | src/eye_timeline/data.py:75 | counted PRESETS.
- "One of five steps, with the reasons and the checks run" | src/eye_timeline/agent.py:10 | read ACTIONS and MESSAGES.
- "A very dark, very bright or very blurred photo leads to a retake request." | src/eye_timeline/vision.py:49 | pressed both bad photo buttons on the live demo; the evaluation reads 8 of 8 unusable photos as unusable.
- "Code rejects drafts with digits or a few listed words." | src/eye_timeline/agent.py:82 | read check_message().
- "The check is short: \"Do not come in today\" would pass it." | src/eye_timeline/agent.py:87 | check_message("Do not come in today.", "see_today") returned None.
- "The app sends nothing to a patient." | src/eye_timeline/api.py:145 | read the routes: no send code.
- "A version passes if it catches all 8 new spots and misses at most one case in each other group of 8." | src/eye_timeline/evals.py:54 | ran the eval command: v2 passes, v1 is blocked.
- "Code names the production version." | src/eye_timeline/vision.py:10 | PRODUCTION is a constant.
- "reviews are shared by all visitors, capped at 200 and reset on restart." | src/eye_timeline/api.py:30 | read REVIEWS and MAX_REVIEWS.
- "there is no upload of real photos, no clinic system and no notification." | src/eye_timeline/api.py:96 | read all routes.

## Not run

The model branch was run only through the live demo's model button.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
