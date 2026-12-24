import os

# Must be set before numpy loads: one maths thread keeps small shared machines and results steady.
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_name, "1")
