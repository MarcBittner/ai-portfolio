# site-signal-chain-predictor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://site-signal-chain-predictor-demo.tanglement.dev

![main screen](docs/screenshot.png)

An architect or builder wants to hear about a project before it is announced. The clues are scattered: a court filing, a listing, two deeds, a line in city minutes. This demo joins them per site, throws out repeats and stale clues, gives a score with its reasons, and writes a note a client may safely see. All places and records are invented.

## Try it

Press **Reset sample data** first if someone else has used the demo.

1. On **Quarry Street, lots 14, 16 and 18**, press **Connect signals**. You see **78 Pursue**: 9 records are 5 counted events. A **Hidden link** shows that lots 14 and 16 were bought under two company names with one agent address.
2. Press **Pull next week's records**. The sale of lot 16 is cancelled. The link disappears and the score drops to **50 Watch**, down 28.
3. Press **Pull next week's records** again. Lot 18 is sold to the same agent, and city minutes mention a six-storey building. The score rises to **91 Pursue**, up 41.
4. Press **Draft client brief**. The note cites record numbers and leaves out the owners' court filings. The line above it says whether a model or the rules wrote it.
5. Add `The owner is getting divorced.` to **Client brief (edit before sending)** and press **Check brief**. You see **Do not send** and the reason.

The other sites show the limits: **7 Elm Court** has five records about one private event and stays at 8. **40 Harbor Row** is capped at 10 by a landmark listing.

## Why it is built this way

- The score is calculated by code, not by a language model. Each record shows whether it counted and why, so a person can argue with it.
- One event reported five times counts once. A follow-on counts for more only if it comes after its cause and soon enough. Loud is not the same as likely.
- A private life event is a weak clue that can never make a lead alone and never goes to a client. It helps find a site. It is nobody else's business.
- A model has two narrow jobs: reading a free-text note and wording the client brief. Code checks both. A note reading must quote the note. A brief must not mention private events, sound certain, change the score or cite anything that is not public counted evidence. Otherwise the rules answer.

## Technical details

- Python 3.11 and FastAPI (`/docs`). React 18 and TypeScript built with Vite. One Docker image.
- `rules.py` matches address spellings to lots, removes repeats, cancellations, old and out-of-order records, finds shared agents and combines the weights. `reader.py` holds the model calls and checks.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, the rules answer and the screen says so.
- State is which week each site has reached. It is held in memory, shared by visitors and cleared on restart.
- Tests: pytest for the scoring rule, the brief check, model failure and the API. Vitest for the screen logic.
- Not included: real data feeds, weights learned from outcomes, matching of real-world addresses beyond the listed spellings, sign-in. The brief check is a word and reference check, so a person must still read the note.

```sh
docker build -t site-signal-chain-predictor . && docker run -p 8080:8080 site-signal-chain-predictor
```
