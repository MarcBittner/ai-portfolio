import os

# Set before numpy loads, also over a value from outside: more threads would change the last digits and with them
# the fingerprint.
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
