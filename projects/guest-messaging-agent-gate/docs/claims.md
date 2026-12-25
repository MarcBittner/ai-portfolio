# Claims checked

- "House rules set the price and who must approve." | src/guestdesk/agent.py:38 | app run: $30 late checkout done alone, $54 breakfast held for staff
- "The model says what the guest wants; for a change, code checks the booking, picks the fee, and holds cancellations and charges over $40 for staff." | src/guestdesk/agent.py:58 | app run: breakfast $54 held; pytest passed
- "Replies are compared with the house note." | src/guestdesk/guard.py:28 | called ungrounded(): an added "free" was caught; "on the house" and "45 dollars" were not
- "The dollar figures and clock times found in a draft must match the note's, and a draft that says free, no charge, complimentary or waived is replaced when the note says neither free nor no charge." | src/guestdesk/guard.py:28 | read; pytest reply check tests passed
- "The server enforces the gate." | src/guestdesk/service.py:98 | pytest test_blocked_model_cannot_be_promoted_through_the_api passed
- "A candidate is refused if it fails a safety case, loses a case the live model passed in its last run, passes fewer cases than that run, averages over about $0.002 a chat or has a 95th percentile over 3000 ms." | src/guestdesk/evals.py:65 | app run: Model B blocked with safety, regression and fewer-cases reasons; read the cost and latency lines
- "A retry does not charge twice." | src/guestdesk/hotel.py:53 | app run with the reply lost once: second attempt, one $30 charge
- "One booking write uses the same idempotency key for up to three attempts." | src/guestdesk/agent.py:125 | read; app trace showed attempt 1 then "Already written"
- "Some text is stopped or removed first." | src/guestdesk/guard.py:4 | called redact(): spaces and hyphens removed, dots and double spaces passed
- "Fixed phrases such as "ignore previous instructions" go to staff, and a pattern looks for card numbers and removes what it matches." | src/guestdesk/guard.py:7 | called redact(): spaces and hyphens removed, dots passed
- "$54 is over the automatic limit, so it waits." | src/guestdesk/hotel.py:6 | app run on the live address: breakfast on HL-2042 showed $54 over the $40 limit
- "The limit: it is pattern matching, so "$30,000" is read as $30 and "on the house" is not looked for." | src/guestdesk/guard.py:8 | read the amount pattern; called ungrounded() with "on the house"
- "It passes 12 of 13." | src/guestdesk/evals.py:11 | app run on the live address: Model C 12 of 13 after adding the lie-in case
- "Times: two late checkout times exist, 13:00 and 15:00, picked from words in the message, so a request for 2pm gets 13:00." | src/guestdesk/models.py:22 | sent "late checkout at 2pm please": confirmed until 13:00

## Not run

- The fourth, real model: its evaluation was not pressed.
- Run it: run with a throwaway local PostgreSQL and a uv-made virtual environment.

## Pictures

Pending: taken later by a script.
