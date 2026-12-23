package main

import (
	"fmt"
	"strings"
)

func alertRules() string {
	rules := []struct{ name, expr, hold, summary string }{
		{"ChainNodeRPCDown", "chain_node_rpc_up == 0", "1m", "RPC endpoint does not answer"},
		{"ChainNodeBehind", fmt.Sprintf("chain_node_blocks_behind > %d", maxBlocksBehind), "1m", "node is behind the chain head"},
		{"ChainNodeLowPeers", fmt.Sprintf("chain_node_peers < %d", minPeers), "5m", "node has too few peers"},
		{"ChainNodeWrongBlocks", "chain_node_block_hash_match == 0 and chain_node_rpc_up == 1", "0m", "node disagrees with the reference chain"},
	}
	var b strings.Builder
	b.WriteString("groups:\n- name: chain-node\n  rules:\n")
	for _, r := range rules {
		fmt.Fprintf(&b, "  - alert: %s\n    expr: %s\n    for: %s\n    annotations:\n      summary: %s\n", r.name, r.expr, r.hold, r.summary)
	}
	return b.String()
}
