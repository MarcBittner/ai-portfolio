// Package cachereadiness embeds the page and the sample files.
package cachereadiness

import "embed"

//go:embed web infra/plans/*/plan.json infra/plans/drift/state.json
var Files embed.FS
