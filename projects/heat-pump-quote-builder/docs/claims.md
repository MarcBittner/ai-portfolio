# Claims

- "The model reads notes and code sets prices." | src/heatquote/pricing.py:37 | ran the quote with no model; the model reply is only used in extract.py
- "The limit: a wrongly read fact can give a wrong price." | src/heatquote/pricing.py:37 | quote() prices whatever facts it gets
- "Made-up quotes from the model are caught." | src/heatquote/extract.py:23 | pytest: a made-up panel quote was rejected
- "Quoted words that are not in the notes are rejected, as is a whole number whose digits are not in its quote." | src/heatquote/extract.py:26 | same test
- "The limit: a quote of punctuation, a decimal number or unrelated words can pass." | src/heatquote/extract.py:32 | _supported("ducts","good","Visited",...) returned True
- "A missing area, panel size or ductwork stops the quote." | src/heatquote/facts.py:19 | incomplete note: Build quote disabled; REQUIRED are the three with no default
- "The limit: the reader assumes values for other facts it does not find, and takes \"ducts are not good\" as good." | src/heatquote/facts.py:37 | read_offline("Ducts are not good.") gave good
- "Booking prices the job again." | src/heatquote/views.py:96 | tests/test_api.py sends total 1 and the board shows the real total
- "The limit: the facts themselves come from the browser." | src/heatquote/views.py:97 | read book()
- "The slot says why." | src/heatquote/schedule.py:32 | app showed the utility sign-off as the longest wait
- "The limit: crews and their busy days are made up." | src/heatquote/schedule.py:6 | read the CREWS table
- "How the offline rules score on ten hand-labelled notes" | src/heatquote/evaluate.py:7 | opened Reader accuracy: 10 notes
- "Unless you have edited a fact or pressed **Build quote** meanwhile, the model's supported facts then replace theirs." | frontend/app.tsx:74 | read readNotes, edit and price
- "Limits: the note box takes 2,000 characters; past 2,000 booked quotes the oldest is deleted." | src/heatquote/views.py:20 | read the two caps

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available.
- Docker build: not run. The commands above were run instead, with gunicorn on another port.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
