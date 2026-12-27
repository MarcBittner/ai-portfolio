# What the real cluster did

Output of `python lab/real_cluster.py` on 27 December 2026: Slurm 23.11.4 and Open MPI 4.1.6 from Ubuntu 24.04, nftables 1.0.9,
four hosts in network namespaces on one machine. Each job runs on two nodes. Under "loaded under a running job" and "with the
bridge" the rules were loaded 4 seconds into a job of 8 seconds, so 4 seconds of work were left. `MpiDefault` is `pmix`.

What it shows: a running `srun` on a login host hangs, and so does an MPI job that opens its first connection after the switch.
MPI jobs whose connections were already open went on. Without the PMIx line, Slurm killed the MPI job (code 137).

```
no rules, no ranges | srun: ended with code 0 after 2 s, last output: round 2
no rules, no ranges | srun in a batch job: ended with code 0 after 6 s, last output: round 2
no rules, no ranges | srun of an MPI program: ended with code 0 after 5 s, last output: round 2
no rules, no ranges | mpirun: ended with code 0 after 6 s, last output: round 2
the draft, no ranges | srun: STILL WAITING after 16 s, no output
the draft, no ranges | srun in a batch job: ended with code 0 after 3 s, last output: round 2
the draft, no ranges | srun of an MPI program: STILL WAITING after 16 s, no output
the draft, no ranges | mpirun: STILL WAITING after 16 s, no output
the written rules and ranges | srun: ended with code 0 after 2 s, last output: round 2
the written rules and ranges | srun in a batch job: ended with code 0 after 5 s, last output: round 2
the written rules and ranges | srun of an MPI program: ended with code 0 after 4 s, last output: round 2
the written rules and ranges | mpirun: ended with code 0 after 6 s, last output: round 2
written rules loaded under a running job | srun: STILL WAITING after 22 s, last output: round 3
written rules loaded under a running job | srun in a batch job: ended with code 0 after 7 s, last output: round 8
written rules loaded under a running job | srun of an MPI program: ended with code 0 after 6 s, last output: round 8
written rules loaded under a running job | mpirun: ended with code 0 after 6 s, last output: round 8
written rules loaded under a running job | mpirun, first message after 6 s: STILL WAITING after 22 s, no output
same, with the bridge | srun: ended with code 0 after 4 s, last output: round 8
same, with the bridge | srun in a batch job: ended with code 0 after 5 s, last output: round 8
same, with the bridge | srun of an MPI program: ended with code 0 after 6 s, last output: round 8
same, with the bridge | mpirun: ended with code 0 after 6 s, last output: round 8
same, with the bridge | mpirun, first message after 6 s: ended with code 0 after 14 s, last output: round 8
the written rules without the PMIx line | srun of an MPI program: ended with code 137 after 5 s, no output
only controller to srun closed | srun: ended with code 0 after 2 s, last output: round 2
```
