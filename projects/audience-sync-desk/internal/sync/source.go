package sync

import _ "embed"

//go:embed draft.go
var DraftSource string

//go:embed reviewed.go
var ReviewedSource string
