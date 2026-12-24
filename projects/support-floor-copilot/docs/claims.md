# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**Rules decide, and no language model is involved.** The agent projects the next four intervals from live volume, forecast and staff, so the same input gives the same answer. The forecast is a fixed curve and does not learn." | src/support_floor_copilot/agent.py:70 | Read the package: no model call and no network call. Sent the same request twice: same answer. forecast() is a sine curve in data.py.
- "**Old or odd numbers stop it.** It does not act for a queue whose feed is two intervals late, or on one sudden jump until it repeats. The guard covers the queue in need. A silent queue can still lend an agent, judged on its forecast." | src/support_floor_copilot/agent.py:81 | Opened the silent feed situation at 10:45: "Not acting on this queue". Stepped to 09:45 in the surge: held. Then altered the data so phones were short while chat was silent: it proposed taking Lena K. from Chat, which is the limit named.
- "**The customer's rules bind the agent.** A proposal on its own does not take someone off phones if fewer than three would stay, but approving two proposals of one interval can go below three. The agent grants extra time twice a day at most and leaves a moved person alone for two hours. Sickness can still push phones below three." | src/support_floor_copilot/agent.py:150 | 120 random shifts with random answers: no phone queue below three without sickness, no move out of phones below three, no third extra-time offer used, no second move of a person inside 8 intervals. In the sick-call situation phones start at 2.
- "**Spending needs a person.** Moves may run on their own if the lending queue stays under half its waiting target. Extra time has no automatic setting, in the page or in the API. There is no sign-in, so whoever has the page open is that person." | src/support_floor_copilot/api.py:17 | Posted overtime "auto" to the API: 422. In 120 random shifts no extra time was applied without an operator. The page has two settings for it.
- "Nine checks run on the three situations" | src/support_floor_copilot/agent.py:303 | Pressed the button: "All checks passed." with nine lines.
- "Three scripted shifts: a chat surge, two people calling in sick, and a silent chat feed" | src/support_floor_copilot/data.py:49 | Counted three buttons in the page and opened each.
- "The minutes above target stand at 56, against 109 with no agent." | src/support_floor_copilot/agent.py:276 | Approved only the move, stepped to 11:00: 55.9 and 108.8 before rounding.
- "That cuts the worst chat wait from 33.7 to 15.0 minutes." | src/support_floor_copilot/agent.py:174 | Read the proposal in the page: 33.7 to 15.0.
- "**Results in the demo:** over a full shift on automatic, with extra time left unanswered, the minutes above target fall from 400 to 96 in the chat surge. The situations were written for this demo, so this says little about a real floor." | src/support_floor_copilot/agent.py:276 | Ran the full shift with moves on auto and no answers: 96.3 against 400.0 with no agent.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- `pytest -q`: 14 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
