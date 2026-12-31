# Environment parity check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://env-parity-check.demo.tanglement.ai)

Before a release goes to production, this compares the Terragrunt inputs of dev, pre-staging
and production. It answers three things: should the release go, what blocks it, and how to get back.

The service and its data are made up. Nothing connects to a cloud account.

## Use

Open the page and press **Take the tour**, or paste your own inputs (without real secrets).

## What blocks a release

A secret written into the inputs (its value is not shown back), a version or port that differs
between pre-staging and production, an environment variable set in only one of the two, a feature flag
missing in production, production in one zone or without deletion protection, a publicly reachable
database, backups kept under 7 days, and a migration that drops or renames data.

Dev is shown beside the others but not judged. The reader takes `key = value`, maps and lists of
plain values. It does not evaluate functions, includes or `dependency` blocks, and it does not call
AWS or any language model. The rollback steps use `SERVICE` as a placeholder for your service name.

## Run locally

    pip install -e '.[dev]'
    uvicorn parity.api:app --app-dir src
    pytest
