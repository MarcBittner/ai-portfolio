# biomarker-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://biomarker-release-desk-demo.tanglement.dev

![release desk screen](docs/screenshot.png)

A company that sells home blood tests has a small engineering team, and coding agents write many of its first drafts. A wrong unit conversion can tell a member their result is normal when it is high. This desk takes each change to the results pipeline from a written spec to live: tests built from the spec, a replay on stored readings, a second engineer, and a clinician when a flag would move. The members, engineers and readings are invented.

## Try it

1. Press **Reset sample data**. The top line shows 6 HbA1c readings rejected, and **Accept HbA1c in mmol/mol** reads **Fix needed**: the draft forgot the offset, so 48 mmol/mol comes out as 4.4 % instead of 6.5 %.
2. Set **Offset** to `2.152` and press **Save new draft**. Both tests pass. **Replay on stored readings** shows rejected readings going from 6 to 0.
3. Press **Run automated review**, choose **Marcus** under **Reviewer**, press **Approve**, then **Deploy**. Rejected drops to 0 and the release log records it. Choosing Priya, who wrote it, is refused.
4. Open **Flag hs-CRP above 2.0 mg/L**, run the review and approve as **Dana**. **Deploy** stays off: 7 reported results would change flag. Press **Record clinical sign-off** and it can ship.
5. Press **Roll back last release**. The readings are processed again with the previous rules.

## Why it is built this way

- The spec's examples are the tests. They run against the draft rules with the same code that processes live readings.
- Passing tests is not enough, so each draft is also replayed on stored readings. The reviewer sees what would change for members and for billing before it ships.
- Editing a draft clears the review and both approvals. An approval never carries over to numbers nobody looked at.
- The server enforces every gate. A greyed-out button is only a convenience.

## Technical details

- TypeScript throughout: a Fastify API, a React front end built with Vite, PostgreSQL 15.
- New readings (`POST /api/readings`) go into a queue table. A worker claims them with `for update skip locked`, converts, flags and stores the result. A release or rollback queues every reading again.
- The automated review is a set of checks in code. If `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint, a model writes the findings instead, and the screen says which you are reading. A review never approves anything.
- Tests (Vitest, against a real PostgreSQL in CI): the unit rules, the failing and fixed conversion, self-approval, the clinical sign-off, duplicate billing and the queue.
- Not included: sign-in, user roles (anyone can press the clinical sign-off), a real lab feed, or a deploy to real infrastructure. "Deploy" switches the rules this app runs. Visitors share one database, and it resets on restart.

```sh
docker build -t biomarker-release-desk . && docker run -p 8080:8080 biomarker-release-desk
```
