# Claims and what was run to check them

Run on this code with Python 3.13 and Chromium, on a local server. The model was a stand-in server that returned a chosen reply.

- "The longest step the firm can act on is medical records requests, at 59 days." | src/blueprint/analysis.py:56 | read the line above the table in Chromium
- "4 of 10 steps are usually done by someone other than the manual says." | src/blueprint/analysis.py:67 | same line in Chromium
- "The records chaser is ticked and tops the list: 732 staff hours a year for 2 weeks of building." | src/blueprint/analysis.py:86 | opened the tab in Chromium and read the figures
- "The Rivera file is not ready: one clinic is overdue after 47 days and one bill was not requested." | src/blueprint/agent.py:53 | pressed Run agent in Chromium: Cedar Spine Clinic overdue 47 days, Harbor Point Imaging not requested, 2 drafts
- "It caught 22 of 23 missing providers." | src/blueprint/agent.py:104 | pressed the button in Chromium: 22 of 23, 1 missed, 0 false alarms
- "**The model suggests names, code decides what is missing.**" | src/blueprint/agent.py:53 | stand-in model returned names; the status of each came from reconcile. Error 500 from the model: name rules used
- "**A name must be in the note, word for word.**" | src/blueprint/agent.py:37 | stand-in model returned names that are not in the note: listed as rejected
- "In a test, part of a longer name was accepted as another provider, and a wellness center was not caught, so that file still said ready." | src/blueprint/agent.py:39 | stand-in model returned "Ridge Hospital" from "Mercy Ridge Hospital": accepted. Added "Quillmont Wellness Center" to the complete file: ready
- "**The agent drafts, a person sends.**" | src/blueprint/agent.py:91 | read api.py: no route sends or approves a letter
- "**The check includes a miss.**" | src/blueprint/files.py:50 | pressed the button in Chromium: one file is listed under Missed
- "The check uses the name rules alone, so it says nothing about how well a model does." | src/blueprint/agent.py:108 | read the call: reconcile(f) gets no model names

## Not run

- The live address: this network refuses it. The Try it steps were done on a local server from the same code.
- The build of the `Dockerfile`: not tried. The commands under Run it were run.
- A real language model: none was reachable, a stand-in server was used.
- The other case types on the first tab were not chosen in the browser.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
