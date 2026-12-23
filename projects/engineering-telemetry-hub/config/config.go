// Package config holds the ownership and baseline rules reviewed with the code.
package config

import _ "embed"

//go:embed ownership.json
var Ownership []byte
