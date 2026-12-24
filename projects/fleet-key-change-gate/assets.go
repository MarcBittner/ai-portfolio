// Package assets carries the files that the page shows and the control process uses.
package assets

import "embed"

//go:embed plans rules/alerts.yml infra/terraform infra/keygate-ci.yml infra/k8s
var Files embed.FS
