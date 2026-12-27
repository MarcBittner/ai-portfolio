# What the real cluster did

Output of `python lab/real_cluster.py` on 27 December 2026: Slurm 23.11.4 and Open MPI 4.1.6 from Ubuntu 24.04, nftables 1.0.9,
four hosts in network namespaces on one machine. Each job runs on two nodes. In the last block the rules were loaded 4 seconds
into a job of 8 seconds, so 4 seconds of work were left.

```
no rules, no ranges | srun: ended with code 0 after 2 s, last output: round 2
no rules, no ranges | srun in a batch job: ended with code 0 after 3 s, last output: round 2
no rules, no ranges | mpirun: ended with code 0 after 5 s, last output: round 2
the draft, no ranges | srun: STILL WAITING after 16 s, no output
the draft, no ranges | srun in a batch job: ended with code 0 after 3 s, last output: round 2
the draft, no ranges | mpirun: STILL WAITING after 16 s, no output
the written rules and ranges | srun: ended with code 0 after 2 s, last output: round 2
the written rules and ranges | srun in a batch job: ended with code 0 after 3 s, last output: round 2
the written rules and ranges | mpirun: ended with code 0 after 5 s, last output: round 2
written rules loaded under a running job | srun: STILL WAITING after 22 s, last output: round 3
written rules loaded under a running job | srun in a batch job: STILL WAITING after 22 s, last output: round 8
written rules loaded under a running job | mpirun: STILL WAITING after 22 s, last output: round 8
same, with the bridge | srun: ended with code 0 after 4 s, last output: round 8
same, with the bridge | srun in a batch job: ended with code 0 after 5 s, last output: round 8
same, with the bridge | mpirun: ended with code 0 after 7 s, last output: round 8
only controller to srun closed | srun: ended with code 0 after 2 s, last output: round 2
```
