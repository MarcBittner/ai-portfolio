# dialog-flow-design-studio

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Design, test and refine a support agent that talks to customers by voice, chat and SMS. The example is a made-up home energy supplier, where people ask about bills, send meter readings, move house, report power cuts and ask for more time to pay.

**Live demo:** https://dialog-flow-design-studio-demo.tanglement.dev

## Try it (about three minutes)

1. **Journeys.** Six intents, what customers say for each, the steps of the flow and the contact-centre queue behind it. The same content downloads as a workshop handout.
2. **Talk to it.** Run "outage with medical equipment", then switch the channel: the same turn becomes spoken text with keypad options, chat quick replies or SMS segments. Switch persona to hear Nova or Rex. The handoff packet appears under the conversation.
3. **Test and refine.** Ten scripted conversations run against the first draft and the revised version. The draft saves a meter reading without reading it back and skips the medical equipment question; the revision fixes both. The compiled prompts sit beside the results.
4. **Understanding.** Intent results on phrasings kept out of training.

## What is real and what is not

- The replies come from written dialog flows and a small local intent classifier. No language model is called.
- The prompt is compiled from the persona, intents and rules, ready to give to a model. Each rule in it is also enforced by the dialog engine, which is what the tests check.
- Voice means voice-shaped text (spoken numbers, keypad options). There is no audio and no telephony connection; the handoff packet is what a contact-centre platform would receive.
- The company, accounts and amounts are invented. The held-out phrasings are few and hand-written, so their score is a regression check, not an accuracy claim.

## Technical details

Python 3.11, FastAPI, one HTML page. The server keeps no sessions: each request replays the conversation. `nlu.py` is TF-IDF over words and character trigrams with nearest-utterance scoring; `agent.py` is the dialog engine, channel renderers, prompt compiler and handoff; `design.py` holds the intents, personas and rules; `testing.py` holds the scripted conversations.

```bash
pip install -e ".[dev]" && pytest -q && ruff check src tests
PYTHONPATH=src uvicorn dialogstudio.api:app --port 8080
```
