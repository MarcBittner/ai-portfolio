# Claims and where they are backed

- "The draft opens ports 60001-60400, but `slurm.conf` sets no `SrunPortRange`, so 400 of 28,232 ports are open." | tests/test_desk.py:35 | pytest: 60999 - 32768 + 1 = 28232, and 60001 to 60400 are 400 of them
- "The 20 needs get through and nothing else does." | tests/test_desk.py:56 | pytest: the written files are read back and held against the needs
- "4 of 6 running jobs can hang, because they took their ports before the change." | tests/test_desk.py:63 | pytest: jobs 48211, 48217, 48230 and 48236
- "Each rule splits the traffic into the part it matches and the rest, so one closed port in 28,232 is found." | tests/test_nft.py:74 | pytest: the parts of a followed box add up to the whole box
- "The 2,100 files and 315,000 packets of one run gave no difference." | tests/kernel_check.py:1 | python tests/kernel_check.py 700 with the seeds 2, 3 and 4, 150 packets for each file
- "On four small hosts the draft hung `srun` and `mpirun`, a switch under running jobs hung them too, and the bridge let them end." | lab/results.md:9 | python lab/real_cluster.py
- "Linux hands out ports 32768 to 60999 by default, and the app assumes that." | src/defaultdeny/cluster.py:13 | cat /proc/sys/net/ipv4/ip_local_port_range
