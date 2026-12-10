package forge

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"sort"
	"strings"

	"gopkg.in/yaml.v3"
)

// Plan is the only thing the model decides.
type Plan struct {
	Images []string          `json:"images"`
	Expose []Port            `json:"expose"`
	Egress []string          `json:"egress"`
	Writes map[string]string `json:"writes,omitempty"`
}

// registry stands in for the build-side registry lookup that turns a tag into a digest.
var registry = map[string]bool{
	"registry.example/status-board:1.4.0":         true,
	"registry.example/status-board-migrate:1.4.0": true,
	"registry.example/telemetry-relay:0.9.2":      true,
	"registry.example/map-tiles:2.1.0":            true,
}

func digestOf(image string) string {
	h := sha256.Sum256([]byte(image))
	return "sha256:" + hex.EncodeToString(h[:])
}

func Pin(image string) (string, bool) {
	if !registry[image] || strings.HasSuffix(image, ":latest") {
		return image, false
	}
	return image + "@" + digestOf(image), true
}

type obj = map[string]any

func Render(f Facts, p Plan) map[string]string {
	images := []string{}
	for _, i := range p.Images {
		pinned, _ := Pin(i)
		images = append(images, pinned)
	}
	sort.Strings(images)
	files := append(append([]string{}, f.Manifests...), "uds-package.yaml")
	zarf := obj{
		"kind":     "ZarfPackageConfig",
		"metadata": obj{"name": f.Name, "version": "0.1.0"},
		"components": []obj{{
			"name": f.Name, "required": true,
			"manifests": []obj{{"name": f.Name, "namespace": f.Name, "files": files}},
			"images":    images,
		}},
	}
	expose := []obj{}
	for _, e := range p.Expose {
		expose = append(expose, obj{"service": e.Service, "selector": obj{"app": e.Service}, "gateway": "tenant", "host": e.Service, "port": e.Port})
	}
	allow := []obj{{"direction": "Ingress", "remoteGenerated": "IntraNamespace"}}
	for _, h := range p.Egress {
		if h == "*" || strings.EqualFold(h, "anywhere") {
			allow = append(allow, obj{"direction": "Egress", "remoteGenerated": "Anywhere"})
		} else {
			allow = append(allow, obj{"direction": "Egress", "remoteHost": h, "port": 443})
		}
	}
	uds := obj{
		"apiVersion": "uds.dev/v1alpha1", "kind": "Package",
		"metadata": obj{"name": f.Name, "namespace": f.Name},
		"spec":     obj{"network": obj{"expose": expose, "allow": allow}},
	}
	return map[string]string{"zarf.yaml": marshal(zarf), "uds-package.yaml": marshal(uds)}
}

func marshal(v any) string {
	b, err := yaml.Marshal(v)
	if err != nil {
		return fmt.Sprintf("# %v", err)
	}
	return string(b)
}
