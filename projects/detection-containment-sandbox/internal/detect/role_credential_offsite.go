package detect

import (
	"fmt"
	"net/netip"
)

var companyRanges = []netip.Prefix{netip.MustParsePrefix("10.0.0.0/8"), netip.MustParsePrefix("192.0.2.0/24")}

// A machine role's temporary credential used from an address the company does not own.
var roleCredentialOffsite = Rule{
	ID: "cloud.role_credential_offsite", Name: "Workload credential used from outside the company network",
	Technique: "T1078.004", Severity: "critical", Source: "cloud", File: "role_credential_offsite.go",
	Run: func(events []Event, _ Tuning) []Match {
		byRole := map[string]int{}
		var out []Match
		for _, e := range events {
			if e.Source != "cloud" || e.Fields["principalType"] != "workload_role" {
				continue
			}
			ip, err := netip.ParseAddr(e.Fields["sourceIP"])
			if err != nil || owned(ip) {
				continue
			}
			role := e.Fields["principal"]
			if i, seen := byRole[role]; seen {
				out[i].Evidence = append(out[i].Evidence, e.ID)
				continue
			}
			byRole[role] = len(out)
			out = append(out, Match{e.Asset, fmt.Sprintf("role %s called %s from %s", role, e.Action, ip), []string{e.ID}})
		}
		return out
	},
}

func owned(ip netip.Addr) bool {
	for _, p := range companyRanges {
		if p.Contains(ip) {
			return true
		}
	}
	return false
}
