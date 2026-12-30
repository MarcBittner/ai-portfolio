# Containment Clock Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://containment-clock-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A security leader has to contain attacks in minutes without stopping people who are doing real
work. This app replays one made-up day of a learning platform shared by many customers, with three
attacks in it, against three detections. You set when each fires and what happens next, and read the
minutes to contain, the records reached and whose real work was stopped.

**Live demo: [containment-clock-desk.demo.tanglement.ai](https://containment-clock-desk.demo.tanglement.ai)**

Every customer, person, record and event is made up. Nothing is connected to a real system.

## Try it

The page opens with a four-step tour.

1. The inherited policy contains 0 of 3 attacks inside 15 minutes and 6,100 records are reached.
2. Cut off cross-customer reads at 50 records: the token is stopped in 1 minute, and so is a support engineer who had approval.
3. Trust approved tickets: the engineer is left alone, the token is still stopped in 1 minute.
4. **Find the best policy** tries 90 combinations: 3 of 3 contained, 180 records reached, nobody wrongly cut off.

## Run it

    pip install -e ".[dev]"
    uvicorn clockdesk.api:app --app-dir src --port 8080
    pytest -q

## Limits

The day is fixed and small (86 events). The best policy is the best for this day only; on real logs
it would be tried on days it was not chosen on.
