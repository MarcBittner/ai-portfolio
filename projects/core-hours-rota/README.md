# Core hours and on-call across US time zones

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://core-hours-rota.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

A remote engineering team spread from Puerto Rico to Guam is about to triple. Someone has to say which hours
everyone shares, which meetings leave people out, and who gets woken up. This app works that out and writes
it down as a team agreement.

**Live demo: [core-hours-rota.demo.tanglement.ai](https://core-hours-rota.demo.tanglement.ai)**

The team, hires and meetings are made up.

![Night hours on call per person, quarter by quarter, for one rota, two shifts and three shifts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/core-hours-rota/docs/screenshot.png)

## Try it

1. Press **Start the tour**, or read the five parts in order.
2. Under **The team**, change how many people work in each place, today and in a year.
3. Under **Core hours**, set the start to 8 AM and the end to 12 PM, then press the button that offers a better block.
4. Under **On-call**, compare the rows. With 24 people, two shifts beat one rota by little. From 50 people, three shifts cut the worst night load far more.
5. Press **Copy the agreement**.

## How it decides

- **Core hours.** A person counts when the whole block is inside their working day in both January and July. Arizona, Hawaii, Puerto Rico and Guam keep their clock all year, so their local hours move.
- **Shifts.** It tries every handoff hour (shifts of 6 to 14 hours) and every way to give each place to a shift, and keeps the one where the person with the most night hours has the fewest. Night is 10 PM to 7 AM local.
- **Smallest rota.** A split is refused when any shift has fewer people than you allow.

Limits: a place is never split between shifts. Holidays, leave and a backup on-call person are not counted. Hiring is assumed to be even over the four quarters.

## Run it

```bash
go run .        # http://localhost:8080
go test ./...
```

## License

Proprietary, all rights reserved. See [LICENSE](LICENSE).
