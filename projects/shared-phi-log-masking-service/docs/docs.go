// Package docs embeds the design document so the running service can serve it.
package docs

import _ "embed"

//go:embed DESIGN.md
var Design []byte
