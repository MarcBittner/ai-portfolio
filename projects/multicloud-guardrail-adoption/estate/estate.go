// Package estate holds the invented teams, their configuration today and on the paved road.
package estate

import (
	"embed"
	"strings"
)

//go:embed teams paved released.txt
var files embed.FS

type Team struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Cloud string `json:"cloud"`
}

var Teams = []Team{
	{"ads-delivery", "Ads delivery", "GCP"},
	{"engine-build", "Engine build", "AWS"},
	{"player-services", "Player services", "Azure"},
	{"ai-agents", "AI agents", "GCP"},
}

func Released() []string {
	b, _ := files.ReadFile("released.txt")
	return strings.Fields(string(b))
}

// Files returns a team's Terraform and Kubernetes text.
func Files(team string, paved bool) (tf, k8s []byte) {
	dir := "teams/"
	if paved {
		dir = "paved/"
	}
	tf, _ = files.ReadFile(dir + team + "/main.tf")
	k8s, _ = files.ReadFile(dir + team + "/cluster.yaml")
	return tf, k8s
}
