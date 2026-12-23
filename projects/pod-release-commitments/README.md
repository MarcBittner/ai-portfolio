# pod-release-commitments

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pod-release-commitments-demo.tanglement.dev

![release board with promises, odds, held changes](docs/screenshot.png)

An engineering manager with three small teams has promised a release. Coding agents now write much of the work, so changes arrive faster than people can check them. This screen shows which promises will make the date, which changes may not ship yet, and who on the team is overloaded. The software, teams and people are invented.

## Try it

1. Press **Start over**. The top card reads **8%** chance that everything ships on time, with **5** changes held.
2. Click **Indirect rate pools**. Under change **CH-201**, choose **Cal Okafor** in **Reviewer** and press **Sign off**. It is refused: Cal ran the agent that wrote the change.
3. Choose **Mara Lindqvist** and press **Sign off**. CH-201 reads **Ready to release**, and her review count in **Team health** goes up by one.
4. Press **Move out of release** on **Cost report export** and on **Saved pipeline views**. The chance rises to **91%**.
5. Press **Move out of release** on **Timesheet correction audit trail**. It is refused because another team's work waits on it. Then press **Write release update** for the note to send the product team.

## Why it is built this way

- The odds are simulated from each team's last eight weeks of finished work, not from dates someone typed. Waiting on another team is part of the calculation.
- Changes that post money or touch the timesheet record need two people. Whoever ran the agent cannot be one of them, so a person is always accountable.
- A sign-off cannot clear failing tests or an agent that used access it was never given. The work has to be redone.
- The release update is assembled from the board by code, so it cannot claim more than the data shows.

## Technical details

- Java 21, Spring Boot 3.5 REST API, Spring JDBC with parameterised SQL.
- H2 in memory as the relational database (`schema.sql`, `data.sql`). Decisions are stored per browser and are lost on restart.
- React 18 and TypeScript, built with Vite into the same jar. One Docker image.
- Forecast: 4000 seeded trials, one work queue per team, fractional weeks. "Likely done" is the week reached in 85% of trials.
- Tests: JUnit for the gate rules, sign-off refusals, dependencies and the forecast; Vitest for the status labels. Both run in CI.
- Not included: sign-in, a real link to a code host or issue tracker, editing teams or commitments.

Run it:

```
docker build -t pod-release-commitments . && docker run --rm -p 8080:8080 pod-release-commitments
```
