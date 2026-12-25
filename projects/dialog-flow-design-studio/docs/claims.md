# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "Written flows and a small local classifier produce the replies, so the same messages give the same answers." | src/dialogstudio/nlu.py:31 | replayed the outage script live on three channels: same replies; sums use math.fsum
- "The limit: it knows six requests, and unrelated text can still be taken for one of them." | src/dialogstudio/design.py:5 | run copy: "my dog is blue" opened the medical equipment question
- "The rules in the revised prompt are also rules in the dialog engine." | src/dialogstudio/design.py:81 | ran the tests live on both versions; in the run copy each of the five rules changed a result
- "The five rules cover unclear openings, confirmation, the safety question, upset customers and repeated questions." | src/dialogstudio/design.py:81 | pressed Show the compiled prompts live: five numbered rules in v2
- "The revised version reads an account change back before making it." | src/dialogstudio/agent.py:120 | run copy and live: the outage and meter flows stop at "Is that right?"
- "The limit: agreement is found by looking for words such as yes or correct, so "that is not correct" goes through." | src/dialogstudio/agent.py:58 | run copy: that reply recorded the reading
- "The safety question takes the first yes or no in the reply, so "no idea" is taken as no." | src/dialogstudio/design.py:53 | run copy: "no idea, i am not sure" stored safety as no
- "The server keeps no conversation between turns." | src/dialogstudio/api.py:49 | read the handler: state is built new for each request
- "The limit: one request takes up to 30 messages, and each is cut at 300 characters." | src/dialogstudio/api.py:22 | read the model and line 49 of the handler
- "The first draft passes 3 of 10 scripted conversations and the revision passes 10, with a reason for each failure." | src/dialogstudio/testing.py:31 | pressed Run tests on both versions live: v1 3/10, v2 10/10
- "Held-out set: the 19 sentences are few and written by hand." | src/dialogstudio/nlu.py:43 | live page shows 19 of 19

## Not run

- Docker build: no Docker here.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
