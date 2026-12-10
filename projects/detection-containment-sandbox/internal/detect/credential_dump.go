package detect

import (
	"fmt"
	"slices"
	"strings"
)

var credentialStores = []string{"lsass.exe", "/etc/shadow", "login.keychain-db"}

// A process opening the place where passwords live.
var credentialDump = Rule{
	ID: "endpoint.credential_store_read", Name: "Unexpected process reads a credential store",
	Technique: "T1003", Severity: "high", Source: "endpoint", File: "credential_dump.go",
	Run: func(events []Event, t Tuning) []Match {
		var out []Match
		for _, e := range events {
			if e.Action != "file_read" || !slices.Contains(credentialStores, e.Fields["target"]) {
				continue
			}
			// Trust is by signed path, never by process name: an attacker can name a file anything.
			if slices.Contains(t.TrustedReaders, e.Fields["path"]) && e.Fields["signed"] == "true" {
				continue
			}
			if t.ServersOnly && !strings.HasPrefix(e.Asset, "srv-") {
				continue
			}
			out = append(out, Match{e.Asset, fmt.Sprintf("%s read %s", e.Fields["path"], e.Fields["target"]), []string{e.ID}})
		}
		return out
	},
}
