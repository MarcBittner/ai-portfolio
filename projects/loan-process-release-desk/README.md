# Loan Process Release Desk

**Live demo:** https://loan-process-release-desk.demo.tanglement.ai

Change a lending process without stranding applications that are half way through it. All people and figures are made up.

- A loan process as a BPMN 2.0 file (`process/loan-v7.bpmn`), run by a small engine written for this demo (not Camunda).
- A release check: pick a change and see, for each waiting application, whether it is unchanged, takes another path, misses a new check or is stranded. A release that strands work is refused until you say where it goes.
- A GraphQL API (Apollo Server) that decides per field what each role receives. The role switch is a demo control, not a sign-in.
- An Angular front end that works on a phone, with a guided tour.

TypeScript and Node throughout. State is per visitor and in memory.

```
npm ci && npm test && npm run build && npm start   # http://localhost:8080
```
