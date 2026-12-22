// Package assets embeds the sample Terraform, its plans, the Rego policy and the page.
package assets

import "embed"

//go:embed plans terraform/changes policy/gate.rego web
var FS embed.FS
