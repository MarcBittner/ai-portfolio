# drilling-api-support-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drilling-api-support-desk-demo.tanglement.dev

![support inbox with a ticket diagnosed](docs/screenshot.png)

A developer builds an app on a drilling data API, and a request fails or quietly returns the wrong rows. This desk runs the request, names the cause, corrects it and writes Python and JavaScript the developer can run. The answer can then go to the FAQ and to the engineering team. The API, wells and tickets are invented.

## Try it

1. Open **My query returns an empty list** and press **Run their request**. You see HTTP 200 and no records.
2. Press **Find the cause**. It says both times are in milliseconds, shows the corrected request and reads **Checked: HTTP 200, 60 of 60 matching rows received**. Python and JavaScript examples appear below.
3. Press **Publish to FAQ**, then the **FAQ** tab. The answer is there, with a how-to page in Markdown.
4. Open **Check a request** and press **Find the cause** on the filled-in request. It lists five faults and the fixed request.
5. Open **For engineering** to see which API changes would have prevented these tickets.

## Why it is built this way

- A fix is only called checked after the corrected request has been run and gave what the developer asked for. A 200 with no rows does not pass.
- The causes come from fixed rules, not a language model, so the same request always gets the same answer and each rule has a test.
- The developer says what they want (some rows, the newest reading, every row). The request alone cannot show that the first row is the oldest one.
- Every example we hand out is executed in the tests against a running server.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). The page is plain HTML and JavaScript.
- `mockapi.py` is the invented data API, `diagnose.py` the rules, `samples.py` the example code.
- The server keeps no state. The FAQ and engineering list live in your browser tab and **Reset** clears them.
- Tests: pytest covers each ticket, bad input and the API over HTTP, and runs the Python and JavaScript examples (JavaScript needs Node 18 or later).
- Not included: sign-in, real rig data, POST requests, streaming.

```sh
docker build -t drilling-api-support-desk . && docker run -p 8080:8080 drilling-api-support-desk
```
