import pytest
from fastapi.testclient import TestClient

from movedesk import sge, sizing
from movedesk.main import app
from movedesk.samples import SAMPLES

client = TestClient(app)


def move(script, history="", use_measured=False):
    r = client.post("/api/move", json={"script": script, "history": history, "use_measured": use_measured})
    assert r.status_code == 200, r.text
    return r.json()


def test_memory_per_slot_stays_per_cpu():
    out = sge.translate("#!/bin/bash\n#$ -pe smp 8\n#$ -l h_vmem=4G\necho $NSLOTS\n")["script"]
    assert "#SBATCH --cpus-per-task=8" in out
    assert "#SBATCH --mem-per-cpu=4G" in out
    assert "--mem=4G" not in out
    assert "echo $SLURM_CPUS_PER_TASK" in out


def test_array_logs_and_variables():
    out = sge.translate("#$ -t 1-100:2\n#$ -tc 10\n#$ -o logs/$JOB_NAME.$JOB_ID.$TASK_ID\n#$ -j y\nf=${SGE_TASK_ID}.csv\n")["script"]
    assert "#SBATCH --array=1-100:2%10" in out
    assert "#SBATCH --output=logs/%x.%A.%a" in out
    assert "--error" not in out
    assert "f=${SLURM_ARRAY_TASK_ID}.csv" in out


def test_every_directive_is_translated_or_reported():
    result = sge.translate("#$ -l h_rt=3600 -q gpu.q\n#$ -hold_jid prep\n#$ -ckpt my_ckpt\n")
    assert "#SBATCH --time=01:00:00" in result["script"]
    assert "#SBATCH --partition=gpu" in result["script"]
    rows = {r["from"]: r for r in result["rows"]}
    assert rows["-hold_jid prep"]["status"] == "by hand"
    assert rows["-ckpt my_ckpt"]["status"] == "by hand"
    assert "# NOT TRANSLATED: -ckpt my_ckpt" in result["script"]


def test_measured_sizes_replace_the_request():
    s = SAMPLES[0]
    asked = move(s["script"], s["history"])
    sized = move(s["script"], s["history"], True)
    assert sized["sizing"]["after"]["mem_gb"] < asked["sizing"]["before"]["mem_gb"]
    assert sized["sizing"]["after"]["per_node"] > sized["sizing"]["before"]["per_node"]
    assert asked["script"] != sized["script"]


def test_measured_memory_above_request_raises_it():
    hist = "elapsed_min,max_rss_gb,cores_used,gpu_util_pct\n" + "50,30,1,0\n" * 6
    after = move("#$ -l h_vmem=8G\n#$ -l h_rt=2:00:00\nrun\n", hist, True)["sizing"]["after"]
    assert after["mem_gb"] == 36


def test_too_few_runs_changes_nothing():
    result = move("#$ -l h_vmem=8G\nrun\n", "elapsed_min,max_rss_gb,cores_used,gpu_util_pct\n5,1,1,0\n", True)
    assert result["sizing"]["after"] is None
    assert "#SBATCH --mem=8G" in result["script"]


def test_reproducibility_findings():
    text = "module load python cuda/12.4\npip install numpy torch==2.4.0\napptainer exec docker://pytorch/pytorch:latest python a.py\n"
    found = " | ".join(f["what"] for f in move(text)["checks"])
    for piece in ("module python", "numpy", "pytorch:latest", "set -euo pipefail"):
        assert piece in found
    assert "cuda" not in found
    assert "torch" not in found.replace("pytorch", "")


@pytest.mark.parametrize("payload,field", [
    ({"script": "  "}, "script"),
    ({"script": "#$ -t x\n"}, "script"),
    ({"script": "#$ -N a\n", "history": "nonsense\n1,2\n"}, "history"),
    ({"script": "x" * 20_001}, "script"),
])
def test_wrong_input_names_the_field(payload, field):
    r = client.post("/api/move", json=payload)
    assert r.status_code == 422, r.text
    assert r.json()["detail"][0]["loc"][-1] == field


def test_all_samples_and_page():
    for s in SAMPLES:
        assert sizing.parse_history(s["history"])
        assert move(s["script"], s["history"], True)["apptainer"].startswith("Bootstrap: docker")
    assert client.get("/health").json() == {"ok": True}
    assert "made up" in client.get("/").text
