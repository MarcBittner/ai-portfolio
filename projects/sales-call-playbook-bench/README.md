# Sales Call Playbook Bench

A sales team wants a voice agent to take inbound calls, and needs to know what it may say before it
talks to a buyer. Here a person with no code sets the playbook, plays the caller, runs test calls
and checks a finished transcript. The seller, prices and callers are made up.

**Live demo: [sales-call-playbook-bench.demo.tanglement.ai](https://sales-call-playbook-bench.demo.tanglement.ai)**

## What a visitor can do
- Talk as the caller and see what the agent said, what it wanted to say, and which rule changed it.
- Change the list price, discount limit, hand-over team size, rules and objection answers.
- See nine test calls run again on every change, and which ones a change breaks.
- Paste a transcript and get the faults by line number.
- Follow a four step tour.

## Limits
Text only: no phone call, no speech, no AI model. Fixed rules read the caller's words and write the
reply a model would draft, so the guard has something to stop. Nothing is saved: a reload starts over.

## Stack
TypeScript, React, Next.js (static export). A small Python server serves the built files.

## Run
```
npm ci
npm test
npm run build
docker build -t bench . && docker run -p 8080:8080 bench
```
