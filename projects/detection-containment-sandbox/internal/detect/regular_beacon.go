package detect

import (
	"fmt"
	"slices"
)

// Malware checking in: many outbound calls to one external address at near-identical intervals.
var regularBeacon = Rule{
	ID: "network.regular_beacon", Name: "Machine-regular outbound connections to one address",
	Technique: "T1071.001", Severity: "high", Source: "network", File: "regular_beacon.go",
	Run: func(events []Event, t Tuning) []Match {
		need := t.MinBeacons
		if need == 0 {
			need = 5
		}
		type pair struct{ asset, dest string }
		var order []pair
		flows := map[pair][]Event{}
		for _, e := range events {
			if e.Source != "network" || e.Action != "connect" || slices.Contains(t.TrustedBeacons, e.Fields["dest"]) {
				continue
			}
			k := pair{e.Asset, e.Fields["dest"]}
			if flows[k] == nil {
				order = append(order, k)
			}
			flows[k] = append(flows[k], e)
		}
		var out []Match
		for _, k := range order {
			f := flows[k]
			if len(f) < need || len(f) < 3 {
				continue
			}
			lo, hi := f[1].At-f[0].At, f[1].At-f[0].At
			ids := []string{f[0].ID}
			for i := 1; i < len(f); i++ {
				gap := f[i].At - f[i-1].At
				lo, hi = min(lo, gap), max(hi, gap)
				ids = append(ids, f[i].ID)
			}
			if hi > 0 && float64(hi-lo)/float64(hi) <= 0.10 {
				out = append(out, Match{k.asset, fmt.Sprintf("%d connections to %s, every %d to %d s", len(f), k.dest, lo, hi), ids})
			}
		}
		return out
	},
}
