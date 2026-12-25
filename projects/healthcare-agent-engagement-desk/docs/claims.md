# Claims checked

- "The four system tools only read." | src/hcedesk/agent.py:20 | read the four get_ functions; app run showed the four calls
- "Approval needs the proposal's role." | src/hcedesk/api.py:167 | app run: wrong role refused, pharmacist approved
- "The cause comes from rules over the four reads." | src/hcedesk/agent.py:65 | read diagnose(); app showed "authorization expired" for the first patient
- "They are checked in a fixed order: shipped, unsigned, not eligible, authorization expired, missing diagnosis, address mismatch." | src/hcedesk/agent.py:65 | read
- "Traces are masked before they are returned." | src/hcedesk/agent.py:12 | app trace showed P-***1 and [address]; Dr. Osei was shown
- "Patient numbers, the listed addresses and phone numbers of the form 555-0101 are replaced in tool results." | src/hcedesk/agent.py:16 | read redact(); app run
- "The server works out each gate." | src/hcedesk/engagement.py:75 | app run: all six gates read done after the steps
- "Six refills in a queue; investigate one and approve a fix where it proposes one" | src/hcedesk/systems.py:6 | app showed six rows; one refill had shipped
- "Seven checks, four of them blocking" | src/hcedesk/engagement.py:40 | app showed 4 of 7 confirmed
- "Sessions: each page load is a new session held in memory, with at most 200 kept, so a reload starts over." | src/hcedesk/api.py:17 | read MAX_SESSIONS and the page script

## Not run

- Nothing in Try it was skipped.

## Pictures

Pending: taken later by a script.
