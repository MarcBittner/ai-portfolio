# Patent source connector desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patent-source-connector-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![MCP](https://img.shields.io/badge/MCP-SDK-444444)](https://modelcontextprotocol.io/)

A patent agent is asked "could this patent still block us?". The filing date cannot answer that:
a patent can lapse years before its term ends. This app adds a legal status register to the agent
in three stages, while some of the register's fields and codes are still not understood.

**Live demo: [patent-source-connector-desk-demo.tanglement.dev](https://patent-source-connector-desk-demo.tanglement.dev)**

Every patent, company and record is invented. Nothing here is legal advice.

## Try it

1. Press **Ask** with search only. The open pump seal patents come back as not determined.
2. Press **Add legal status**, then **Ask** again. One is shown lapsed for an unpaid fee, with the record cited.
3. Set **Make the new source misbehave** to a renamed field and ask again. No status is guessed.
4. Press **Check draft**. Each sentence is marked supported, contradicted or not checked.
5. Press **Run 8 questions** to compare two versions of the answering rules.

**Guided tour** walks through the same steps.

## What is inside

- A thin connector for the new source (`src/register.ts`). Unmapped codes, missing fields and dates that could be read two ways are reported, not filled in.
- Tools and the answering rules served over MCP (`src/mcp.ts`, `POST /mcp?stage=3`). The page's own agent calls them through an MCP client.
- A draft checker that compares status, owner and term year with the records (`src/check.ts`). It reads only those three kinds of claim.
- Eight labelled questions that score rules v1 and v2 (`src/evaluate.ts`).

No language model runs here: a small rule planner picks the tools, so every step repeats exactly.

## Stack

TypeScript on Node 22 with `node:http`, `@modelcontextprotocol/sdk`, `zod`, one TypeScript file for the page, Node's test runner. Data is held in memory.

## Run it

```
npm ci
npm test
npm start   # http://localhost:8080
```
