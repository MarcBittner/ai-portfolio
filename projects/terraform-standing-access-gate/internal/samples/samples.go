// Package samples holds the pull requests used by the guided walk. All names are invented.
package samples

import (
	"embed"
	"io/fs"

	"standinggate/internal/policy"
)

//go:embed data
var data embed.FS

type PR struct {
	ID        string        `json:"id"`
	Title     string        `json:"title"`
	About     string        `json:"about"`
	Requester string        `json:"requester"`
	Files     []policy.File `json:"files"`
}

func All() []PR {
	prs := []PR{
		{ID: "standing", Title: "#214 Give dana access to debug withdrawals", Requester: "dana",
			About: "I need to read the wallet service logs for 2 hours to find out why withdrawals are stuck."},
		{ID: "breakglass", Title: "#215 On-call break-glass role", Requester: "sam",
			About: "On call tonight, I may need to restart the trading service in the next 3 hours."},
		{ID: "jit", Title: "#216 Same need as #214, just-in-time", Requester: "dana",
			About: "I need to read the wallet service logs for 2 hours to find out why withdrawals are stuck."},
	}
	for i := range prs {
		entries, _ := fs.ReadDir(data, "data/"+prs[i].ID)
		for _, e := range entries {
			b, _ := fs.ReadFile(data, "data/"+prs[i].ID+"/"+e.Name())
			prs[i].Files = append(prs[i].Files, policy.File{Path: e.Name(), Content: string(b)})
		}
	}
	return prs
}
