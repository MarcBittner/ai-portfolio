import os

# Set before numpy loads. More threads would change the last digits and with them the fingerprint.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
