"""Made-up scripts and run histories."""

_HEAD = "elapsed_min,max_rss_gb,cores_used,gpu_util_pct\n"


def _history(rows):
    return _HEAD + "".join(",".join(map(str, r)) + "\n" for r in rows)


SAMPLES = [
    {
        "name": "GPU training run",
        "script": """#!/bin/bash
#$ -N train-segmenter
#$ -q gpu.q
#$ -pe smp 32
#$ -l h_vmem=8G
#$ -l h_rt=48:00:00
#$ -l gpu=1
#$ -cwd -V
#$ -o logs/$JOB_NAME.$JOB_ID.out
#$ -j y
#$ -M researcher@example.org
#$ -m ea

module load cuda python/3.11
pip install --user numpy torch==2.4.0 pandas
apptainer exec --nv docker://pytorch/pytorch:latest \\
    python train.py --threads $NSLOTS --scratch $TMPDIR
""",
        "history": _history([(610, 22, 5, 71), (655, 24, 6, 68), (590, 21, 5, 74), (702, 27, 6, 66),
                             (640, 23, 5, 70), (668, 25, 6, 72), (615, 22, 5, 69)]),
    },
    {
        "name": "Parameter sweep (array job)",
        "script": """#!/bin/bash
#$ -N sweep
#$ -t 1-500
#$ -tc 40
#$ -l h_vmem=16G
#$ -l h_rt=12:00:00
#$ -o logs/$JOB_NAME.$TASK_ID.log
#$ -P modelling
#$ -hold_jid prepare-inputs

module load R
Rscript fit.R --case ${SGE_TASK_ID} --workdir $SGE_O_WORKDIR
""",
        "history": _history([(38, 2.1, 1, 0), (41, 2.4, 1, 0), (35, 1.9, 1, 0), (52, 3.0, 1, 0),
                             (44, 2.6, 1, 0), (39, 2.2, 1, 0), (47, 2.8, 1, 0), (36, 2.0, 1, 0)]),
    },
    {
        "name": "MPI solver",
        "script": """#!/bin/bash
#$ -N solver
#$ -pe mpi 128
#$ -l h_vmem=2G
#$ -l h_rt=8:00:00
#$ -l exclusive=true
#$ -ckpt solver_ckpt
#$ -S /bin/bash
#$ -cwd

module load openmpi
mpirun -np $NSLOTS -machinefile $PE_HOSTFILE ./solver input.dat
""",
        "history": _history([(410, 1.4, 1, 0), (432, 1.5, 1, 0), (398, 1.4, 1, 0), (455, 1.6, 1, 0),
                             (421, 1.5, 1, 0), (440, 1.5, 1, 0)]),
    },
]
