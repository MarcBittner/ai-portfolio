import json
import os
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, request, send_from_directory

from . import db, survey
from .note import method_note
from .rake import margin_of_error, rake

KEEP_RUNS = 50

# {question} is only ever a key of survey.QUESTIONS.
OUTREACH_SQL = """SELECT r.region, r.age_group,
       COUNT(*) AS respondents,
       SUM(w.weight * r.{question}) / SUM(w.weight) AS share_yes,
       (SELECT share FROM targets WHERE variable = 'region' AND level = r.region)
         * (SELECT share FROM targets WHERE variable = 'age_group' AND level = r.age_group) AS population_share
FROM weights AS w
JOIN respondents AS r ON r.id = w.respondent_id
WHERE w.run_id = ?
GROUP BY r.region, r.age_group
ORDER BY (1 - share_yes) * population_share DESC"""


def create_app(db_path: str | None = None) -> Flask:
    path = db_path or os.environ.get("DB_PATH", "/tmp/survey.db")
    dist = Path(os.environ.get("WEB_DIST", "web/dist")).resolve()
    db.init(path)
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 10_000

    def con():
        if "con" not in g:
            g.con = db.connect(path)
        return g.con

    @app.teardown_appcontext
    def close(_exc):
        if "con" in g:
            g.pop("con").close()

    def respondents():
        return [dict(r) for r in con().execute("SELECT * FROM respondents ORDER BY id")]

    def targets(variables):
        out = {v: {} for v in variables}
        for row in con().execute("SELECT * FROM targets"):
            if row["variable"] in out:
                out[row["variable"]][row["level"]] = row["share"]
        return out

    def load(run_id: int) -> dict:
        row = con().execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            abort(404)
        run = dict(row) | {"variables": json.loads(row["variables"])}
        joined = [dict(r) for r in con().execute(
            "SELECT r.*, w.weight FROM weights w JOIN respondents r ON r.id = w.respondent_id WHERE w.run_id = ?",
            (run_id,))]
        total = sum(r["weight"] for r in joined)
        run["n"] = len(joined)
        run["results"] = []
        for key, text in survey.QUESTIONS.items():
            weighted = sum(r["weight"] * r[key] for r in joined) / total
            run["results"].append({
                "key": key, "question": text,
                "unweighted": sum(r[key] for r in joined) / len(joined),
                "weighted": weighted,
                "margin": margin_of_error(weighted, run["effective_n"]),
            })
        run["composition"] = []
        for variable, spec in survey.VARIABLES.items():
            for level, (population, _) in spec["levels"].items():
                mine = [r for r in joined if r[variable] == level]
                run["composition"].append({
                    "variable": variable, "label": spec["label"], "level": level, "population": population,
                    "sample": len(mine) / len(joined), "weighted": sum(r["weight"] for r in mine) / total,
                })
        return run

    @app.get("/health")
    def health():
        con().execute("SELECT 1 FROM respondents LIMIT 1")
        return jsonify(status="ok")

    @app.get("/api/meta")
    def meta():
        return jsonify(
            variables=[{"key": k, "label": v["label"]} for k, v in survey.VARIABLES.items()],
            questions=[{"key": k, "text": v} for k, v in survey.QUESTIONS.items()])

    @app.post("/api/runs")
    def create_run():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="send a JSON object"), 400
        variables, cap = body.get("variables"), body.get("cap")
        if not isinstance(variables, list) or any(v not in list(survey.VARIABLES) for v in variables):
            return jsonify(error="variables must be a list of known names"), 400
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or not 1 <= cap <= 20:
            return jsonify(error="the weight cap must be a number from 1 to 20"), 400
        variables = [v for v in survey.VARIABLES if v in variables]
        rows = respondents()
        raked = rake(rows, targets(variables), float(cap))
        c = con()
        with c:
            run_id = c.execute(
                "INSERT INTO runs (variables, cap, iterations, max_gap, design_effect, effective_n, min_weight,"
                " max_weight) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (json.dumps(variables), float(cap), raked.iterations, raked.max_gap, raked.design_effect,
                 raked.effective_n, min(raked.weights), max(raked.weights))).lastrowid
            c.executemany("INSERT INTO weights VALUES (?, ?, ?)",
                          [(run_id, r["id"], w) for r, w in zip(rows, raked.weights)])
            c.execute("DELETE FROM runs WHERE id <= ?", (run_id - KEEP_RUNS,))
        return jsonify(load(run_id)), 201

    @app.get("/api/runs")
    def list_runs():
        rows = con().execute("SELECT * FROM runs ORDER BY id DESC LIMIT 10")
        return jsonify([dict(r) | {"variables": json.loads(r["variables"])} for r in rows])

    @app.get("/api/runs/<int:run_id>")
    def get_run(run_id):
        return jsonify(load(run_id))

    @app.get("/api/runs/<int:run_id>/outreach")
    def outreach(run_id):
        question = request.args.get("question", "heard")
        if question not in survey.QUESTIONS:
            return jsonify(error="unknown question"), 400
        load(run_id)
        sql = OUTREACH_SQL.format(question=question)
        return jsonify(sql=sql, rows=[dict(r) for r in con().execute(sql, (run_id,))])

    @app.get("/api/runs/<int:run_id>/note.md")
    def note(run_id):
        return Response(method_note(load(run_id)), mimetype="text/markdown",
                        headers={"Content-Disposition": f"attachment; filename=method-note-run-{run_id}.md"})

    @app.get("/")
    @app.get("/<path:name>")
    def web(name="index.html"):
        if name.startswith("api/"):
            abort(404)
        return send_from_directory(dist, name)

    return app
