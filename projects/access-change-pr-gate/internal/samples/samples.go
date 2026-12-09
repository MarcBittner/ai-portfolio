// Package samples holds the pull requests used by the guided walk. All names are invented.
package samples

import (
	"embed"
	"io/fs"

	"accessgate/internal/policy"
)

//go:embed data
var data embed.FS

type PR struct {
	ID    string        `json:"id"`
	Title string        `json:"title"`
	Files []policy.File `json:"files"`
}

func All() []PR {
	prs := []PR{
		{ID: "failing", Title: "#101 Add export worker (quick version)"},
		{ID: "passing", Title: "#102 Add export worker (least privilege)"},
		{ID: "multicloud", Title: "#103 GCP, Azure and Crossplane access"},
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
