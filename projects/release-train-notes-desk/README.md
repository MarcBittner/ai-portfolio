# release-train-notes-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-train-notes-desk-demo.tanglement.dev

![release readiness board](docs/screenshot.png)

The person who runs software releases has to say what will ship, what will miss the date, and then tell customers and support what changed. This board holds a release until every item is ready, writes the release notes from what is actually in it, and checks an edited draft against that list. The product, items and dates are invented.

## Try it

1. Press **Reset sample data**. Portal release 27.1 reads **Hold**: 3 of 5 items are not ready, and HUB-107 reads **Will miss**.
2. In release 27.1 press **Move to 27.2** on **HUB-107**. HUB-109 now reads **Needs HUB-107, which now ships in 27.2**. Press **Move to 27.2** on **HUB-109** too.
3. Press **UX sign-off** on **HUB-104**. The release reads **Go**.
4. Press **Publish release notes**. The release locks, with the notes, a customer announcement, a support briefing and a stakeholder summary.
5. Press **Load sample draft**, then **Check draft**. It reports the item that moved, the fix the draft left out and the line that cannot be traced.

## Why it is built this way

- Readiness is worked out from build days, sign-offs, blockers and dependencies. Nobody types a status, so the board cannot say ready when the work is not.
- Publishing is refused by the server until the release is ready. The greyed button is only a convenience.
- Notes are built from the release's own items, so a moved feature drops out of them without anyone remembering to delete it.
- Every line carries an item number. That is what lets a draft written by a person or an AI tool be checked by plain code.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API), plain HTML and JavaScript for the screen.
- State is held in memory, shared by visitors and reset on restart.
- Tests: pytest covers the readiness rules, the draft check and the API, including the steps above.
- Not included: sign-in, a database, a connection to a ticket tracker, sending messages. It calls no AI model.

```sh
docker build -t release-train-notes-desk . && docker run -p 8080:8080 release-train-notes-desk
```
