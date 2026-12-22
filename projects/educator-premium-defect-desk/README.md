# educator-premium-defect-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://educator-premium-defect-desk-demo.tanglement.dev

![defect desk with a failed quote request](docs/screenshot.png)

A team that keeps an insurance quote system running gets reports such as "the quote page crashed" or "my monthly payments are short". Each one has to be reproduced, fixed to match the approved design, tested and released without breaking something else. This demo walks three such defects in an auto premium service for school staff. The people, rules, prices and logs are all invented.

## Try it

1. **INC-2041** is already open. Press **Send quote request**. You see `HTTP 500` and the error in the log.
2. Leave **Quick patch** selected and press **Run unit tests**. The 29 February test passes, but the other three dates now fail.
3. Press **Release patch**. It answers **Release blocked**.
4. Select **Design patch**, press **Run unit tests** (4 of 4 pass), then **Release patch**. A stand-up note appears.
5. Press **Send quote request** again. You see `HTTP 200` and a renewal date of 2029-02-28.

The other two defects in **Open defects** follow the same steps.

## Why it is built this way

- The expected values are written out from the design rule, not calculated by the fixed code, so a wrong fix cannot agree with itself.
- Each defect has a tempting quick patch that fixes the reported case only or breaks another. The tests show why it is not enough.
- The server runs the tests again on release and refuses a failing patch. A disabled button would not be a control.
- The code on screen is read from the same source file that is compiled and run.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API, one page of HTML and JavaScript with no build step.
- `GET /api/quote` returns the premium, the payment schedule, the renewal date and the log lines for that request, with an `X-Correlation-Id` header.
- A released patch is remembered by your browser page only, so one visitor cannot change what another sees. Reload to start again.
- xUnit tests cover all three rule sets, the payment total for every cent from $300 to $2,000, and the API's 200, 400, 409 and 500 responses. CI builds with warnings as errors.
- Not included: sign-in, a database, a real deployment pipeline for the patches.

```sh
docker build -t educator-premium-defect-desk . && docker run -p 8080:8080 educator-premium-defect-desk
```
