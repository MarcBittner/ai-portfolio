# Claims

- "24 backend switches in 2 tiers" | src/fabricplan/topology.py:size | GET /api/design with the defaults, and the browser walk
- "The site now needs 3 tiers, with core switches above the pods" | src/fabricplan/topology.py:size | /api/design with gpus=16384
- "The verdict is HOLD, with a swapped pair, a dead link, low receive power and a wrong neighbour" | src/fabricplan/bringup.py:sample | tests/test_fabric.py sample walk, and the browser walk
- "Leaf ports are split in multiples of eight, so the 2:1 setting can build 1.67:1" | src/fabricplan/topology.py:size | comparison table at 4,096 GPUs shows 1.67
- "8 to 16,384 GPUs at 8 GPUs a server" | src/fabricplan/topology.py:Spec | limits test and 422 on gpus=99999
