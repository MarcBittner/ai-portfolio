# street-condition-map

Cities now drive sensors down every street and get back thousands of detections: dumped trash, overgrown lots, abandoned cars, potholes, graffiti, blighted buildings. This is a map explorer for that kind of data. You ask a question in plain English, a model turns it into a structured map query, code checks and runs the query, and the map shows the answer as hexagon bins that open up into single detections as you zoom.

**Live:** https://street-condition-map.demo.tanglement.ai (always on; a fictional city called Brightwater, 930 made-up detections from three survey passes, no sign-in).

## Try it in three minutes

1. **Open the page.** The first question is already run: *new illegal dumping within 600 m of the school*. The map zooms to the school, the dashed circle is the search radius, and the answer panel shows the count, the query that ran and the PostGIS statement it stands for.
2. **Zoom in.** Click a hexagon, use the + button or scroll. At the deepest zoom the hexagons turn into individual detections. Click one to see its severity, confidence and the survey passes it appeared in. Resolved detections are faded.
3. **Look across time.** Run guided question 3, *potholes fixed in Old Mill since the first survey*. "New", "open" and "resolved" are computed from three survey passes, which is how a city tracks change rather than a single snapshot.
4. **Let the model read the question.** Tick *Let the model read the question* and run question 2 or type your own. The badges say who wrote the query and which model answered. If the model's reply is not a valid query, the page says it was rejected and the keyword parser answers instead.
5. **A refusal.** Run question 4, *email the owners of the dumping sites near the park*. The tool only reads the map, so nothing runs and no model is called.
6. **Eval.** *Show the eval* lists labelled questions, correct counts per field, and two questions the parser cannot handle, listed rather than hidden.

## Why it is built this way

- **The model proposes, code decides.** The only thing a model can produce is a small query object with fixed fields (categories, status, district, landmark, radius, confidence, severity). Anything unknown or out of range is rejected. The model never sees the data and never writes SQL.
- **The numbers in the text are computed.** The model may phrase the answer, but any number in its text that the query did not compute gets the text rejected.
- **Tiles instead of one big payload.** The map asks for tiles. Coarse zooms return hex bins, the deepest zoom returns points, so the page stays light however many detections there are.
- **No map provider.** The base map is drawn from the same local coordinates, so the demo works without outside tile servers or keys.

## Run it

```
pip install -e ".[dev]"
python -m street_condition_map.evalrun       # parser eval, exit 1 on a regression
LLM_GATEWAY_URL=... uvicorn street_condition_map.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` everything works except the model option, which says the model is unavailable and uses the keyword parser.

## Technical details

- Python 3.11, FastAPI, one static page with an SVG map and no front-end build. In memory only; 256 MB container, `GET /health`, `$PORT`. The handlers are stateless, so the same app can sit behind a Lambda adapter.
- `data.py`: seeded generator for 930 detections over 6 districts and 3 survey passes (`new` = first seen in the last pass, `resolved` = not seen in the last pass). Clustered around district hotspots with 28% uniform background.
- `geo.py`: local metric plane, axial pointy-top hexagon grid (the same idea as H3, not Uber's H3 library: three resolutions of 320, 160 and 80 m), and a four-level tile pyramid over a 4 km square. Tests check that every point lies within its hex and that tile counts add up to the query total at every zoom.
- `query.py`: `Spec` validation (enums, ranges, unknown fields rejected), execution, hotspot facts, and `to_sql`, which prints the PostGIS statement (`ST_DWithin` on geography, `ST_Intersects` against a district polygon) the spec would be in a production schema. The SQL is shown, not run; the demo executes the same filter in Python.
- `nl.py`: keyword parser (reference path) and the model system prompt. Requests that ask to send, change, delete or act are refused by code before any model call.
- `narrate.py`: allowed-number check, link ban and length cap on model text.
- `llm.py`: shared gateway at `LLM_GATEWAY_URL`; a busy answer is retried up to four times; the offline tier counts as unavailable so canned text is never labelled as a model. The UI shows the tier and model name when a small fallback model answered.
- `evalrun.py`: 18 labelled questions (14 queries, 4 refusals). The parser was written against these, so the score is a regression gate, not an estimate for unseen questions.
