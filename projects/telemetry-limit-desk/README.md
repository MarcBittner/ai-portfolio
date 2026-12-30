# Telemetry limit desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://telemetry-limit-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A limit that fires on one bad sample wakes people for nothing, and says nothing when a unit stops talking.
This tool replays alert rules over recorded telemetry, so their effect is seen before they are live.

**Live demo: [telemetry-limit-desk.demo.tanglement.ai](https://telemetry-limit-desk.demo.tanglement.ai)**

All units, channels, values and faults are made up. Nothing is sent to any real system.

## Try it

A tour on the page leads through it: replay two instant limits, load a tuned set (hold time, rate of rise,
silence), then acknowledge and resolve an issue with its cause, look at the telemetry and copy the rules as a
Prometheus rule file.

## How it works

- `engine.py`: streams each channel through the rules, closes an alert after 10 quiet seconds, groups alerts on
  one unit into an issue, lists the channels that left their usual band first, and scores against the planted faults.
- `__main__.py`: a standard library HTTP server. The page is plain JavaScript.

## Limits

One recorded pass of ten minutes held in memory, not a live stream. Issue states are kept in the page and are
gone on reload. The Prometheus file has not been loaded into a running Prometheus.

## Run it

`PYTHONPATH=src python3 -m limitdesk` (Python 3.11), tests with `pytest`.
