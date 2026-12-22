# dialog-flow-design-studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://dialog-flow-design-studio.demo.tanglement.ai

![voice conversation about a power cut with its handoff to the contact centre](docs/screenshot.png)

Whoever designs a support assistant has to decide what customers ask for, how the assistant answers on phone, chat and text, and when a person takes over. This studio shows those choices for a home energy supplier and tests a revised design against the first draft. The company, accounts and amounts are invented.

## Try it
1. Under **1. Intents and journeys** read the six intents, what customers say and the steps of each flow. **Workshop handout (Markdown)** downloads the same content.
2. Under **2. Talk to the agent** press **Try: outage with medical equipment**. The agent asks about medical equipment first and the **Handoff to the contact centre** shows `priority: urgent`.
3. Change **Channel** to **Voice**, then **SMS**. Voice adds keypad choices such as *press 1*; SMS adds reply hints and segment counts.
4. Under **3. Test and refine** press **Run tests on both versions**. The result reads **v1: 3/10 · v2: 10/10**, with the reason for each failure. **Show the compiled prompts** prints both prompts.
5. Under **4. Intent understanding on held-out phrasings** read how many unseen phrasings were understood.

## Why it is built this way
- Conversations are written flows plus a small local intent classifier, so every run gives the same result and can be tested.
- Each rule in the prompt is also enforced by the dialog engine, so the tests check behaviour and not wording.
- The server keeps no session and replays the conversation each turn, which makes channel and persona switching exact.

## Technical details
- Python 3.11, FastAPI, one HTML page.
- `nlu.py`: TF-IDF over words and character trigrams. `agent.py`: dialog engine, channel renderers, prompt compiler, handoff. `design.py`: intents, personas, rules. `testing.py`: scripted conversations.
- Tests (pytest): revised version passes every script, the draft skips confirmation and the safety question, held-out phrasings, urgent handoff, channel shaping.
- Not included: a language model, audio or telephony. The held-out set is small and hand-written, so its score is a regression check, not an accuracy claim.

```sh
docker build -t dialog-flow-design-studio . && docker run -p 8080:8080 dialog-flow-design-studio
```
