ci_python
. "$scratch/v/bin/activate"
./run.sh eval --no-venv
python - <<'PY'
import re, sys
text = open("eval-report.md").read()
rows = re.findall(r"\| (\S+) \| (yes|no) \| ([\d.]+) \| ([\d.]+) \|", text)
reranked_mrr = {s: float(m) for s, r, h, m in rows if r == "yes"}
assert reranked_mrr, "no reranked rows parsed from eval-report.md"
failing = {s: m for s, m in reranked_mrr.items() if m < 0.9}
if failing:
    sys.exit(f"retrieval regression — reranked MRR below 0.9: {failing}")
print("eval gate ok:", reranked_mrr)
PY
deactivate
(cd frontend && ci_node)
# The suite again with the image's frozen dependencies, then the production image.
image="projects-ci-build:persona-twin-$$"
docker build --target test -t "$image" .
docker build --target runtime -t "$image" .
docker rmi "$image"
