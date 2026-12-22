# parenting-swap-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://parenting-swap-desk-demo.tanglement.dev

![a message with a complaint in it, the drafted swap request, and the shared calendar](docs/screenshot.png)

Parents who live apart often arrange a changed night by text message. The request gets buried under a complaint, the calendar is never updated, and later they disagree about what was agreed. This desk turns the message into a short, calm request, checks it against their parenting plan, and changes the shared calendar only when the other parent accepts. The family and all data are invented.

## Try it

1. Press **Reset sample data**, then **Draft swap request**. The sample message complains about last Tuesday. The note to Sam asks only for Friday, Jan 8 and offers Wednesday, Jan 13.
2. Under **Night Dana needs covered**, pick **Sat, Jan 23**. A red line says it is Noor's birthday and **Send to Sam** is greyed out. Pick **Fri, Jan 8** again.
3. Add the words **as usual** to the end of **Note to Sam** and click outside the box. The note is blocked for blame. Delete the words and click outside again.
4. Press **Send to Sam**, then **Accept** in Sam's inbox. Jan 8 turns to Sam's colour on the calendar, Jan 13 to Dana's, and the record lists both steps.
5. Open **Release check**. The first prototype is blocked and the current reader passes, with every test message and the one it still gets wrong.

## Why it is built this way

- A parent reviews every draft. The reader can be wrong, and a wrong night is worse than a slow one.
- A language model may only pick dates and a reason from a fixed list. Code rejects any date the message does not contain, and code writes the note, so the model cannot put words in a parent's mouth.
- The server repeats every check when a request is sent and again when it is accepted. A greyed out button is only a convenience.
- The bars for release were fixed as numbers that a build can fail: share read exactly right, no reversed nights, no invented dates.

## Technical details

- TypeScript throughout. Node HTTP server with no framework, React 18 front end built with Vite. State is held in memory, resets on restart and is shared by visitors.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when its answer is rejected, a rule-based reader is used and the screen says so.
- Tests (Vitest) cover the schedule, the plan rules, rejection of model answers, and the send and accept flow. `npm run eval` fails the build if the rule-based reader misses its bars.
- The test messages are invented and the reader was built against them. They catch regressions and do not measure accuracy on real families. The language model is not scored as a set.
- The support ticket counts on the scorecard are invented.
- Not included: sign-in, notifications, holiday schedules beyond one fixed date, mobile app.

```sh
npm ci && npm run build && npm start   # http://localhost:8080
```
