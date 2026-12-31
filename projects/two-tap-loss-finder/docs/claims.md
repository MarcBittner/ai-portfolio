# Claims in the README of two-tap-loss-finder

- The five verdicts and the unknown case | src/twotap/analyze.py | tests/test_twotap.py builds each pair, writes and re-reads the pcap files, and asks for the cause
- "Replay the minute with the change" | src/twotap/sim.py | tests ask for healthy on every replay; simulated only
- "Open them in Wireshark" | src/twotap/pcap.py | classic pcap, raw IPv4 link type; read back by our own parser, not opened in Wireshark itself
