package main

import (
	"crypto/sha256"
	"fmt"
	"strings"
)

const registry = "registry.platform.internal/"

func pinned(ref string) string {
	return fmt.Sprintf("%s%s@sha256:%x", registry, ref, sha256.Sum256([]byte(ref)))
}

// Manifests is the rendered chart output of release 4.2. Build 1 has the faults; build 2 is the rebuild.
func Manifests(build int) string {
	sidecar := registry + "log-shipper:3.1"
	basemap := "https://tiles.example.com/basemap"
	crWave := "0"
	if build > 1 {
		sidecar = pinned("log-shipper:3.1")
		basemap = "http://basemap.imagery.svc.cluster.local/basemap"
		crWave = "2"
	}
	return strings.NewReplacer(
		"$API", pinned("tasking-api:4.2"), "$TILE", pinned("tile-server:4.2"), "$OP", pinned("detector-operator:1.8"),
		"$DET", pinned("change-detector:4.2"), "$SIDE", sidecar, "$BASEMAP", basemap, "$CRW", crWave,
	).Replace(`apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: detectors.imagery.internal
  annotations: {argocd.argoproj.io/sync-wave: "0"}
spec:
  group: imagery.internal
  names: {kind: Detector}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: detector-operator, annotations: {argocd.argoproj.io/sync-wave: "1"}}
spec:
  template:
    spec:
      containers:
        - name: operator
          image: $OP
          env:
            - {name: DETECTOR_IMAGE, value: "$DET"}
---
apiVersion: imagery.internal/v1
kind: Detector
metadata: {name: change-detection, annotations: {argocd.argoproj.io/sync-wave: "$CRW"}}
spec: {replicas: 2}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: tasking-api, annotations: {argocd.argoproj.io/sync-wave: "2"}}
spec:
  template:
    spec:
      containers:
        - {name: api, image: "$API"}
        - {name: logs, image: "$SIDE"}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: tile-server, annotations: {argocd.argoproj.io/sync-wave: "2"}}
spec:
  replicas: 4
  template:
    spec:
      containers:
        - name: tiles
          image: $TILE
          env:
            - {name: BASEMAP_URL, value: "$BASEMAP"}
`)
}

// Zarf is the package definition that ships with each build.
func Zarf(build int) string {
	images := []string{pinned("detector-operator:1.8"), pinned("tasking-api:4.2"), pinned("tile-server:4.2")}
	if build > 1 {
		images = append(images, pinned("change-detector:4.2"), pinned("log-shipper:3.1"))
	}
	return fmt.Sprintf(`kind: ZarfPackageConfig
metadata:
  name: imagery-platform
  version: 4.2.0-build.%d
components:
  - name: platform
    required: true
    charts:
      - {name: imagery-platform, version: 4.2.0, namespace: imagery, localPath: chart}
    images:
      - %s
`, build, strings.Join(images, "\n      - "))
}
