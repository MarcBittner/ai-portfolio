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
	About string        `json:"about"`
	Files []policy.File `json:"files"`
}

func All() []PR {
	prs := []PR{
		{ID: "failing", Title: "#101 Add export worker (quick version)",
			About: "The export worker only reads and writes objects in S3 bucket example-exports, reads the ConfigMap export-settings in namespace payments, and takes its database password from Secret export-db, key password."},
		{ID: "passing", Title: "#102 Add export worker (least privilege)",
			About: "The same worker, with only the access it uses."},
		{ID: "multicloud", Title: "#103 GCP, Azure and Crossplane access",
			About: "CI deploys one service to GCP and Azure resource group metrics. Reports are read by group analysts@example.com. The query frontend runs as service account query/frontend."},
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
