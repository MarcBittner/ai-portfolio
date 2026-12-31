# Mission release desk: no flight plan goes out unchecked

**Live demo: [mission-release-desk.demo.tanglement.ai](https://mission-release-desk.demo.tanglement.ai)**

A drone flight plan is released only after it passes its checks and a second role approves that exact version.
The range, aircraft and people are invented. Nothing flies.

## Try it

Follow the six-step tour on the page, or tap the map and plan a route yourself. Each visitor gets a separate desk.

## What it checks

| Check | Limit |
|---|---|
| Restricted area | no leg may enter it |
| Terrain | 60 m or more, except next to the launch point |
| Range ceiling | 300 m |
| Radio link | 8 km from the launch point |
| Battery | 25 % or more left on landing, still air |
| Firmware | the approved version |

A change to a submitted or approved plan sends it back to draft. Rules: `app/rules.py`. Roles and release: `app/main.py`.

## Stack

React 18 (vendored, no build step), Python and FastAPI. CI runs the tests in `tests/` through `ci.sh`.

## Limits

The roles are a switch on the page, not a sign-in. Desks live in memory. The terrain is two invented hills, and wind is not modelled.
