# unified-profile-agent-bench

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

**Live:** https://unified-profile-agent-bench-demo.tanglement.dev

![Identity resolution rules, match scores and the agent test results](docs/screenshot.png)

A company holds several records for the same customer: one in the CRM, one in the web store, one from a phone call. A support agent needs them joined into one profile. Join too little and the agent misses orders. Join too much and it reads one person's order to someone else. This demo lets you change the matching rules and see at once which of the agent's test calls break. All data is invented.

## Try it

1. Under **Identity resolution rules**, leave the two ticked rules as they are and press **Run agent tests**. You see **8 of 8 passed**.
2. Tick **Phone number alone**. T4 fails: two people share a phone, and the agent now reads out an order where it should have handed the call to a person.
3. Untick it and tick **Email address alone**. T5 fails: a shared family email makes the agent tell Ruth about another person's camp stove.
4. Untick it and tick **Fuzzy last name, first name and postal code**. All calls pass and **Match recall** rises from 88% to 100%.
5. Under **Try a call**, set **Customer says** to `Is a sticking zipper covered by warranty?` and press **Ask agent**. The reply names the article it came from, and the lines below show each step the agent took.

## Why it is built this way

- Matching rules are judged by what the agent does with the result, not only by match scores, because the harm from a bad merge is a wrong answer to a customer.
- A caller who matches two profiles, or none, goes to a person. The agent does not guess.
- Lifetime value, open cases and the segment are SQL over the joined records, so they change when the rules change.
- A language model may reword a reply, and code rejects the rewording if any number or id changed. With no model, the plain reply is used and the screen says so.

## Technical details

- Python 3.11 and FastAPI, SQL run in an in-memory SQLite database, plain JavaScript page. One Docker image, no stored state.
- `resolve.py` normalises email and phone, applies the ticked match rules and groups linked records. `insights.sql` and `segment.sql` build the calculated values.
- `agent.py` holds the topics, their instructions and actions. `retriever.py` is a BM25 search over article paragraphs.
- Tests cover normalisation, each merge failure above, the SQL totals and the API.
- The words used (data streams, unified individual, calculated insight, segment, topics, actions) follow Salesforce Data 360 and Agentforce. This runs on neither product and contains no Apex.
- Not included: sign-in, saving rules, vector search, real connectors.

```sh
docker build -t unified-profile-agent-bench . && docker run -p 8080:8080 unified-profile-agent-bench
```
