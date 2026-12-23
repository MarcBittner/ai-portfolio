# support-agent-golive-suite

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://support-agent-golive-suite-demo.tanglement.dev

![go-live suite with failing cases and one opened](docs/screenshot.png)

An engineer is putting a customer service AI agent live for a client. The same agent template works for every client, but each one has its own sign-in, field names, refund rule and webhooks, and a small mismatch breaks calls. This page runs one set of pre-launch cases against the client's setup, shows where a failing call broke, and lets the engineer fix it and run again. All companies, callers and orders are invented.

## Try it

1. Leave **Client** on *Harbor Outfitters* and press **Run go-live suite**. The banner reads **Not ready: 7 of 9 cases fail**.
2. Click the row **Caller asks where their order is**. You see that the client's system refused the sign-in (401) and every step the agent took.
3. Set **Sign-in scheme** to *bearer* and press **Run go-live suite** again. The banner reads **Ready to go live: 9 of 9 cases pass**.
4. Press **Download handover file** for the settings, what was changed and the results.
5. Change **Client** to *Juniper Home* and run it. Under **Field mapping** set **order status** to `fulfilment.state` and **order total** to `amounts.gross`, then run it again.

*Tideline Tickets* fails two cases: set **Webhook signature covers** to *timestamp.body* and **Refund limit ($)** to 80.

## Why it is built this way

- One template and one connector serve every client. Only settings differ, so a fix to the template reaches all of them.
- Expected answers come from the client's own records and refund rule, never from the settings under test. A wrong setting cannot make its own case pass.
- The suite routes by fixed rules so two runs give the same result. A language model can choose the specialist in **Try one message**, and only a valid choice is accepted.
- Ownership, refund limit and card number removal are checked in code, not asked of a model.

## Technical details

- Python 3.11 and FastAPI. One static page, no build step.
- A router sends each message to an orders, refunds, help article or hand-off agent. Tools: find_customer, get_order, create_refund, open_ticket.
- Help answers are retrieved from the client's articles by word weighting and name the article.
- The connector handles bearer, API key and basic sign-in, field mapping and HMAC-SHA256 webhook checks.
- The two read tools are also served over the Model Context Protocol (JSON-RPC at `/mcp/{client}`), for example `/mcp/harbor`.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint for the optional router.
- Tests (pytest) cover every client's starting faults and fixed setup, redaction, the model router and the MCP calls.
- Not included: a real phone or chat channel, stored settings, sign-in for the page, and real client systems. The client back-ends are simulated inside the app.

```sh
docker build -t support-agent-golive-suite . && docker run -p 8080:8080 support-agent-golive-suite
```
