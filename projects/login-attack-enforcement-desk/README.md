# login-attack-enforcement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://login-attack-enforcement-desk-demo.tanglement.dev

![login attack desk: an attack getting through while every rule is only monitoring](docs/screenshot.png)

A security team at a large online game site is watching thieves try leaked passwords against player accounts, on the website and in the mobile app. The defences are only watching, so nothing is stopped. This demo lets you turn them on one step at a time, see how many accounts are saved and how many real players are inconvenienced, and then work the related bug reports to their deadlines. All players, traffic and bug reports are invented.

## Try it
1. On **Active attack**, in the row **One client trying many accounts** press **challenge**, then **block**. Accounts taken over falls from 62 to 40. No real player is affected.
2. In the row **Mobile request without app attestation** press **challenge**, then **block**. The block is refused because it would lock out 43 real sign-ins.
3. In the row **Leaked password on a new device** press **challenge**. Accounts taken over is now 0 and 46 real players were asked for an extra step.
4. Press **Draft incident note** for a short update in plain words for Legal and Finance.
5. Open **Bounty and fix deadlines**. Set **BB-211 severity** to critical and press **Confirm** to start its 2 day deadline. Press **Retest passed** on BB-198 to close it and pay it. Then press **Apply the fix** and watch the merge check turn green.

**Reset demo** puts everything back.

## Why it is built this way
- A new rule starts by only watching, then challenges, then blocks. A jump to block is refused, because a wrong rule then locks out paying players.
- Block is refused above 0.5% of real sign-ins. The network rule sees most of the attack but also hits players who share a mobile carrier address with it, so it is the wrong tool.
- A finding closes only when a retest passes. Shipping a fix is not the same as fixing it.
- The bug class "password route with no bot check" is removed by a check that reads the route code before merge, so a new route cannot bring it back.

## Technical details
- Python 3.11 and FastAPI (`/docs` lists the API). React 18 and TypeScript, built with Vite.
- One hour of seeded, synthetic sign-in traffic is generated at start. Every rule is evaluated over it in time order, using only what was known at that moment.
- A challenge is assumed to stop every script and to be passed by every real player.
- The merge check parses Python source with `ast`.
- A language model can word the incident note. Code rejects a draft that drops or invents a number and shows the fixed template instead. `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.
- Tests: pytest for the rules, the gate, the finding workflow and the API; Vitest for the screen logic.
- Not included: sign-in to the desk itself, live log ingestion, a real edge or WAF connection, stored state. State is shared by all visitors and resets on restart.

```sh
docker build -t login-attack-enforcement-desk . && docker run -p 8080:8080 login-attack-enforcement-desk
```
