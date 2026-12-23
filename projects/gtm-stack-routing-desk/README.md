# gtm-stack-routing-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gtm-stack-routing-desk-demo.tanglement.dev

![tool stack audit screen](docs/screenshot.png)

A marketing and sales operations owner has two standing problems: paying for tools nobody uses, and inbound leads that wait too long. This desk says which tools to keep, cut, consolidate or reconnect, shows what the routing rules do to speed to lead and pipeline, and writes the procedure for the rules you pick. All data is invented.

## Try it

1. On **Tool stack**, read the savings card: $106,000 a year. In the **Call** column, change **Attribution dashboard** to **Keep**. The savings drop to $84,000. Press **Reset calls**.
2. Open **Lead routing and SLAs**. Under today's rules 33% of qualified leads are touched within SLA, 4 sit unassigned and pipeline is $368,000.
3. Tick all four boxes, from **Send partner referrals to the partner manager** to **Reassign a lead that passes its SLA**. Within SLA rises to 62%, unassigned falls to 0 and pipeline reaches $1,002,000.
4. Scroll to **SOP for these rules**, then press **Download as a Claude skill**. You get a `SKILL.md` with your stages, routing order and SLAs.
5. Open **Ask the data**, press **Which tools have no owner?** and then **Ask**. The answer names them and says who wrote it.

## Why it is built this way

- Every keep or cut call shows its reason, and you can overrule it. The person accountable for the budget decides.
- Routing shows which rule matched each lead, so sales and marketing can argue about a rule instead of a number.
- The procedure and the Claude skill are generated from the same rules that run the numbers, so the document cannot drift from the behaviour.
- A language model words the answers and code checks them. A number that is not in the data, a call to drop a tool you are keeping, or a wrong list of unowned tools is thrown away, and a plain answer written by code is shown instead.

## Technical details

- Python 3.11 and FastAPI (`/docs`), React 18 and TypeScript built with Vite, one Docker image.
- No database. The browser holds your calls and rules and sends them with each request, so visitors do not affect each other.
- Tool usage and leads are seeded sample data. Response times and buyer patience are modelled, not measured.
- The CRM notes in the procedure (flow entry, fields, validation rule) are a written design. Nothing connects to a real CRM.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it every answer is written by code.
- Tests: pytest for the audit, routing, answer checks and API; Vitest for table ordering. Both run in CI.
- Not included: sign-in, saved history, usage or billing imports.

```sh
docker build -t gtm-stack-routing-desk . && docker run -p 8080:8080 gtm-stack-routing-desk
```
