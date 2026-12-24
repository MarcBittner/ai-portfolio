# Claims in the README and what backs them

- "Learner code is read, not run." | src/mentordesk/checks.py:80 | posted code that writes a file and starts a command: no file appeared; 5,000 nested minus signs gave a 500 error, which the README says
- "A reply is refused while patient details are showing." | src/mentordesk/desk.py:95 | tests/test_desk.py; sent the reply straight to the server: 409, and 422 when the reply repeats a number; an NHS number with no spaces and a name with no title went through, which the README says
- "The advice comes from fixed rules, not a model." | src/mentordesk/checks.py:24 | read all of the code: no request leaves the server; the same draft came back twice
- "Urgency has a fixed order." | src/mentordesk/desk.py:55 | tests/test_desk.py; the queue read off the page: patient data, platform fault, two code posts, three questions

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the Forum queue after a reset, with the patient data post open.
- `docs/after.webp`: step 2 after the first "Post reply", with the message that the post still shows patient details.
