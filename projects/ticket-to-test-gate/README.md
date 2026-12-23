# ticket-to-test-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ticket-to-test-gate-demo.tanglement.dev

![pipeline screen with the evaluation table and a generated test](docs/screenshot.png)

A quality team for Windows security software keeps a long list of regression cases that people run by hand. This demo turns each case into an automated C# test, checks that the test can be trusted, and then either merges it or asks a person to sign. All tickets, results and history are invented, and the scan SDK is simulated.

## Try it

1. Press **Reset sample data**.
2. Click **SDK-431**, choose **v1** under **Agent skill**, and press **Run agents**. The test is marked **Flaky** and sent back to the agent.
3. Choose **v2** and press **Run agents** again. It is **Ready** and shows **Merged to CI**.
4. Click **SDK-447** and press **Run agents**. It stops at **Needs human sign-off**. Press **Approve and merge** and watch *multi-user* under **Earned trust by area** move to 5 of 8.
5. Press **Measure agents** to compare the two skill versions on all seven tickets.

## Why it is built this way

- A test that passes proves little. Each one runs ten times on the last release, on the release candidate, and on a build with a bug planted in it. A test that still passes with the bug in place is thrown out.
- Autonomy is earned per product area. An agent merges alone only for low-risk work, in an area where reviewers accepted at least 90% of 20 or more earlier tests unchanged.
- The ticket is screened before the agent reads it: secrets are masked, and text telling the agent to skip review is removed and sends the work to a person.
- A step that no rule can express, such as judging whether a window reads well, stays on the manual list. No test is made up for it.

## Technical details

- C# and .NET 8, ASP.NET Core minimal API, one static page. State is in memory, shared by visitors, and reset on restart.
- The agents are deterministic rules, not a language model, so every run gives the same result. The skill versions are two rule sets; v1 uses a fixed delay, signs in as an administrator and weakens some checks.
- The app runs each test's steps in process. The xUnit suite compiles the C# shown on screen with Roslyn, runs it, and requires the same pass counts.
- The evaluation set is seven tickets written alongside the rules, so it shows the difference between versions and is not a measure of real accuracy.
- Not included: a Jira connection, a real CI merge, real Windows machines or virtual machines, sign-in.

```sh
docker build -t ticket-to-test-gate . && docker run -p 8080:8080 ticket-to-test-gate
```
