package v1alpha1

import _ "embed"

// CRDs is the manifest a real cluster installs. The app checks a visitor's YAML with the same file.
//
//go:embed crds.yaml
var CRDs []byte
