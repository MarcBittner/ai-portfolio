package detect

import (
	"fmt"
	"slices"
)

var webServers = []string{"node", "java", "nginx", "python"}

// A web server that starts a shell and then asks the metadata service for credentials.
var shellThenMetadata = Rule{
	ID: "container.shell_then_metadata", Name: "Web server spawns a shell, then reads cloud credentials",
	Technique: "T1059.004 → T1552.005", Severity: "critical", Source: "container", File: "shell_then_metadata.go",
	Run: func(events []Event, _ Tuning) []Match {
		var out []Match
		shells := map[string]Event{}
		for _, e := range events {
			switch {
			case e.Action == "process_start" && slices.Contains(webServers, e.Fields["parent"]) && isShell(e.Fields["process"]):
				shells[e.Asset] = e
			case e.Action == "connect" && e.Fields["dest"] == "169.254.169.254":
				if s, ok := shells[e.Asset]; ok && e.At-s.At <= 300 {
					out = append(out, Match{e.Asset,
						fmt.Sprintf("%s started %s and %d s later asked the metadata service for credentials", s.Fields["parent"], s.Fields["process"], e.At-s.At),
						[]string{s.ID, e.ID}})
					delete(shells, e.Asset)
				}
			}
		}
		return out
	},
}

func isShell(p string) bool { return p == "sh" || p == "bash" || p == "dash" }
