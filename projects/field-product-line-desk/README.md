# Field product line desk

A product engineer who owns a product line for a public-sector customer has to keep four things straight at once: what the end user was seen doing, what was promised and by when, who is allowed to decide what, and what still blocks the next stage. This page puts them on one screen for a made-up product, an inspection-log assistant used in a vehicle maintenance bay with no signal.

**Live:** https://field-product-line-desk-demo.tanglement.dev · all data is made up.

## Try this (about three minutes)

1. Read the bay visit notes, then **Draft backlog item**. The new item cites the note it came from. The default draft uses no network and no model.
2. Press **Buyer signs ATO**. It is refused. Only the authorizing official can sign an Authority to Operate or an Approval to Connect.
3. Set capacity to **3** and **Re-sequence**: the commitments that no longer fit are named. Set it back to **8**.
4. **Advance stage** is blocked while two items rest on the buyer's word alone. Press **Stop** on PL-5 and PL-6, then advance.
5. Keep advancing. The demo needs the disconnected evaluation; production needs ATO, ATC and a package Delivery can install.
6. Open the views for each head, and read the BACKLOG.md the desk writes for the repository.

## Technical details

TypeScript on Node 22 with no runtime dependencies. `src/core.ts` holds the sequencing (earliest commitment first, inherited by prerequisites, then value per point), the role checks and the stage gates. The browser holds the desk and sends it with each action, so the server is stateless. A model can be asked for an item title through `LLM_GATEWAY_URL`; any failure keeps the local rule-based draft, and the page says which one wrote it. The disconnected evaluation drafts the three observed cases with no network call. It checks the rules path only, not a model.

```
npm install
npm run typecheck && npm test
npm start   # http://localhost:8080
```
