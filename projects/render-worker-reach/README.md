# Render worker reach

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://render-worker-reach.demo.tanglement.ai)

A screenshot service runs a browser on pages its customers write. This tool reads a Terraform
plan and answers: if a page escapes that browser, what can it reach? It lists each path with the
resource that opens it and the change that closes it.

The sample data is made up.

## Use

Open the page and press **Take the tour**, or paste the output of `terraform show -json plan.out`.

## What it checks

Task role access to other snapshots and to secrets, tokens in the container environment,
privileged containers, host metadata credentials, open egress, database ingress, public
addresses, and missing CloudTrail or flow logs. A policy that is not written out in the plan is
reported as not verified, never as a pass.

It does not read permission boundaries, organisation policies, network ACLs, managed policy
documents or anything outside the plan. It does not call AWS or any language model.

## Run locally

    pip install -e '.[dev]'
    uvicorn renderreach.api:app --app-dir src
    pytest
