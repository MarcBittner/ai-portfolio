# pipe-inspection-review

Sewer crews film the inside of pipes, and someone then watches hours of video to find cracks, tree roots, blockages and shifted joints. This demo shows the loop that replaces most of that watching: a detector marks defects on the footage, a person confirms or corrects each mark, and only reviewed findings turn into a risk score, a report and a work order.

**Live:** https://pipe-inspection-review.demo.tanglement.ai (a fictional town, synthetic footage, no sign-in)

![The map of pipes by risk next to the inspection footage with detected defects](docs/screenshot.png)

## Try it in three minutes

1. **Open the page.** The riskiest pipe is already selected. You see a camera view down the pipe, the whole wall unrolled with a box around each suspected defect, and a map of the town coloured by risk. Press *Play footage*.
2. **Filter the map.** Choose *Grade 4 or worse* and *Within 100 m of the creek*. Open the line under the map to see the PostGIS query that filter stands for.
3. **Try to skip the review.** Press *Draft work order*. It is blocked, because nobody has checked the labels yet.
4. **Start a processing run** with *Run with the detector failing twice*. The step retries, succeeds, and then the run waits for a person.
5. **Review.** Confirm, reject or relabel each finding (or *Confirm all remaining*). The waiting run publishes, the risk score updates, and the work order can now be written.
6. **Check the detector.** Press *Score it on 200 labelled frames* for precision and recall per defect type, including the ones it gets wrong.
7. **Look at the API** at `/docs`.

## Why it is built this way

- **A person decides.** The detector proposes. Nothing downstream happens until every label on a pipe has been reviewed.
- **Risk is arithmetic you can read.** Worst defect grade times consequence (pipe size, distance to the creek and the school), with the reasons printed beside the score.
- **The model writes, code checks.** A language model phrases the work order. If it states a number that is not in the reviewed findings, or names a defect nobody confirmed, the draft is thrown away and a template is shown, with the reason.
- **Mistakes are visible.** Shadows, glare and algae are mixed into the footage so the detector produces false alarms, and the score table shows them.

## Run it

```
npm ci
npm test
npm run eval
npm run build && PORT=8080 npm start
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to have a model write work orders. Without it the template is used and labelled.

## Technical details

- TypeScript throughout. Fastify API with JSON-schema validation and a generated OpenAPI document (`/docs`, `/docs/json`). React front end bundled with esbuild; the map, the unrolled wall and the down-the-pipe view are drawn on canvas.
- `src/frames.ts`: seeded renderer for a 720 x 120 unrolled pipe wall with ground-truth boxes for four defect types, plus unlabelled look-alikes.
- `src/detect.ts`: colour masks, connected components and shape rules. It is deliberately classic image processing, not a trained network; the interface (pixels in, boxes with class, confidence and grade out) is where a model would go.
- `src/eval.ts`: precision and recall per class on 200 seeds the app never displays, matched at 0.3 intersection-over-union. A test holds a floor per class. The frames are synthetic and the rules were written against the same generator, so this is a regression gate and not an estimate for real footage.
- `src/geo.ts`, `src/query.ts`: distances on a local metric plane, and the equivalent parameterised PostGIS statement (`ST_DWithin`). The SQL is shown, not run; there is no database in the demo.
- `src/workflow.ts`: ordered activities, bounded retries and a wait released by a review signal. It mirrors how this would be written for Temporal but runs in process and does not survive a restart.
- All state is in memory and shared between visitors; *Reset the demo* restores it. One container, `GET /health`, `$PORT`.
