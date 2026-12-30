# Questionnaire Claim Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://questionnaire-claim-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A college asks a software vendor whether its product is secure, and last year's answer sheet says
Yes to everything. This app checks each answer against its evidence for the product being sold, and
writes what can honestly be sent today.

**Live demo: [questionnaire-claim-desk.demo.tanglement.ai](https://questionnaire-claim-desk.demo.tanglement.ai)**

The vendor, products, checks, findings and dates are made up. Nothing is connected to a real system,
and the questions are our own wording.

## The rules

- An answer is Yes only when the evidence passes, covers that product and is within its age limit.
- Running a check again can prove the answer or expose a gap.
- A gap is accepted only by the business owner of the product, never by security, engineering or sales.
  A risk scored 12 or more out of 27 is accepted for at most 90 days, a lower one for at most 180.
- An acceptance never turns a No into a Yes.

## Try it

The page opens with a four-step tour. Then pick a product, run checks, record a decision and make the
answer sheet to copy.

## Run it

    pip install -e ".[dev]"
    uvicorn claimcheck.api:app --app-dir src --port 8080
    pytest -q

## Limits

Twelve fixed questions on three products. The evidence and the result of each re-check are written
into the code; a real desk would read them from scanners, the identity provider and the vendor
register. Who is signed in is chosen from a list, not proven.
