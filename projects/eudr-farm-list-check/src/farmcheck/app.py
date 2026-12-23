import csv
import io

from flask import Flask, Response, jsonify, request

from . import db, ingest, sample

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 200_000


def rules():
    wanted = request.args.get("rules", "current")
    return wanted if wanted in {r[0] for r in db.RULES} else "current"


def error(message, status):
    return jsonify(error=message), status


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return jsonify(status="ok")


@app.get("/api/lists/sample")
def sample_list():
    with db.connect() as conn:
        list_id = conn.execute("SELECT id FROM farm_lists WHERE sample").fetchone()["id"]
        return jsonify(db.report(conn, list_id, rules()))


@app.get("/api/sample.csv")
def sample_file():
    return Response(sample.sample_csv(), mimetype="text/csv")


@app.post("/api/lists")
def upload():
    body = request.get_json(silent=True)
    text = body.get("csv") if isinstance(body, dict) else None
    if not isinstance(text, str) or "\x00" in text:
        return error("Send JSON with a 'csv' text field.", 400)
    try:
        with db.connect() as conn:
            list_id = db.add_list(conn, "Your pasted list", text)
            return jsonify(db.report(conn, list_id, rules())), 201
    except (ingest.BadList, csv.Error) as e:
        return error(str(e), 422)


@app.get("/api/lists/<int:list_id>")
def one_list(list_id):
    with db.connect() as conn:
        found = db.report(conn, list_id, rules())
    return jsonify(found) if found else error("That list is gone. Load the sample again.", 404)


@app.get("/api/lists/<int:list_id>/farms/<int:row_no>")
def one_farm(list_id, row_no):
    with db.connect() as conn:
        found = db.trace(conn, list_id, row_no, rules())
    return jsonify(found) if found else error("No such farm.", 404)


@app.get("/api/lists/<int:list_id>/export.csv")
def export(list_id):
    with db.connect() as conn:
        found = db.report(conn, list_id, rules())
    if not found:
        return error("No such list.", 404)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["row", "farmer_ref", "verdict", "what_to_fix"])
    for f in found["farms"]:
        why = "; ".join(f"{c['label']}: {c['detail']}" for c in f["checks"] if c["status"] in ("fix", "flag"))
        ref = f["farmer_ref"]
        if ref[:1] in "=+-@":
            ref = "'" + ref
        w.writerow([f["row_no"], ref, f["verdict"], why])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=farm-check.csv"})


@app.get("/api/lists/<int:list_id>/plan")
def plan(list_id):
    with db.connect() as conn:
        return jsonify(db.query_plan(conn, list_id))
