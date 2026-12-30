# Tenant-themed request console

One front end for three made-up organisations and three audiences (member, partner pharmacy, internal
benefits staff). A price check answers at once; a coverage exception waits for a person to decide it.
All names, medicines and prices are invented.

**Live demo: [tenant-themed-request-console.demo.tanglement.ai](https://tenant-themed-request-console.demo.tanglement.ai)**

Stack: React 18, TypeScript, MUI 6, Vite; Python 3.11 and FastAPI behind it.

## Try it

Press **Start guided tour**. It walks through both kinds of interaction, the change of role, a second
organisation's brand and the contrast check.

## Architecture and decisions

| Decision | Why | What it costs |
|---|---|---|
| The server declares each interaction: name, `immediate` or `review`, typed fields. `ContractForm` draws any of them. | A screen calls a named interaction, not an ad hoc endpoint; a new field needs no front-end change. | Field types are limited to the three the kit knows. |
| Authorization and business rules live only in `domain.py`. | The browser is not trusted. The forms a role is offered are a convenience; the server checks every call. | The front end cannot decide anything offline. |
| Data a role may not see is never sent (`view`). The pharmacy gets initials and no reason or note. | Hiding it in the interface would still ship it. | One view per audience to keep true. |
| A review answers `pending` with an id; the state is read back from the request list. | The wait can be hours or days; no connection or open page is assumed. | The demo does not push updates; the list is read again on each change of screen. |
| A brand is a set of theme tokens turned into an MUI theme (`theme.ts`). | One codebase, a distinct look per organisation. | Layout does not differ per brand. |
| A brand that fails 4.5 to 1 contrast cannot be applied. | A colour choice must not make text unreadable. | Some brand colours need a darker variant. |

## Accessibility standard

Every control has a visible label; results are announced in `role="status"`; a wrong input is named
beside its field and receives focus; status is written in words with a symbol, never colour alone; a skip
link leads to the content; controls are at least 44 px tall and show a thick focus outline. New
components in `web/src/kit` follow the same rules.

## Limits

Switching the role stands in for signing in. Requests live in memory per browser tab and are lost when
the server restarts. There is no workflow engine.

## Run it

```
cd web && npm ci && npm test && npm run build && cd ..
pip install -e '.[dev]' && pytest
uvicorn themed_requests.app:app --port 8080
```

The built front end is committed under `src/themed_requests/static`, so the server runs without Node.
