package main

import "fmt"

const (
	maxBlocksBehind = 5
	minPeers        = 8
	passesNeeded    = 3
)

// Observation is what one health check sees on one node.
type Observation struct {
	HTTPUp    bool `json:"httpUp"`
	Syncing   bool `json:"syncing"`
	Behind    int  `json:"behind"`
	Peers     int  `json:"peers"`
	HashMatch bool `json:"hashMatch"`
}

const (
	gateWeb   = "web"
	gateChain = "chain"
)

// failures lists why a gate rejects the node; empty means it passes.
func failures(gate string, o Observation) []string {
	if !o.HTTPUp {
		return []string{"RPC endpoint does not answer"}
	}
	if gate == gateWeb {
		return nil
	}
	var f []string
	if o.Syncing {
		f = append(f, "node reports it is still syncing")
	}
	if o.Behind > maxBlocksBehind {
		f = append(f, fmt.Sprintf("%d blocks behind the reference node (limit %d)", o.Behind, maxBlocksBehind))
	}
	if o.Peers < minPeers {
		f = append(f, fmt.Sprintf("%d peers (minimum %d)", o.Peers, minPeers))
	}
	if !o.HashMatch {
		f = append(f, "block hash differs from the reference node at the same height")
	}
	return f
}
