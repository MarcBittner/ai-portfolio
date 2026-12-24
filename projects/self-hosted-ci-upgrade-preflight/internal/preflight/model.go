// Package preflight checks an install or upgrade of a self-hosted CI server on Kubernetes and explains a failed rollout.
package preflight

import (
	"bytes"
	"errors"
	"fmt"
	"io"

	"gopkg.in/yaml.v3"
)

// Release is what the bundle being installed requires of the cluster it lands in.
type Release struct {
	Version      string
	MinFrom      string
	KubeMin      int
	KubeMax      int
	Images       []string
	MemoryNeedGi int
}

var Target = Release{
	Version: "4.8", MinFrom: "4.7", KubeMin: 33, KubeMax: 35, MemoryNeedGi: 24,
	Images: []string{"api:4.8", "web:4.8", "scheduler:4.8", "migrator:4.8", "dispatcher:4.8", "artifacts:4.8", "otel-collector:0.104"},
}

type Cluster struct {
	KubeMinor      int      `yaml:"kubeMinor" json:"kubeMinor"`
	AirGapped      bool     `yaml:"airGapped" json:"airGapped"`
	Mirror         string   `yaml:"imageMirror" json:"imageMirror"`
	MirrorImages   []string `yaml:"mirrorImages" json:"mirrorImages"`
	StorageClasses []string `yaml:"storageClasses" json:"storageClasses"`
	FreeMemoryGi   int      `yaml:"freeMemoryGi" json:"freeMemoryGi"`
	RestrictedPods bool     `yaml:"restrictedPodSecurity" json:"restrictedPodSecurity"`
	// StoreIssuer is the certificate authority that signed the object store's TLS certificate.
	StoreIssuer    string `yaml:"objectStoreIssuer" json:"objectStoreIssuer"`
	BackupAgeHours int    `yaml:"databaseBackupAgeHours" json:"databaseBackupAgeHours"`
}

// Values is the part of the Helm values file the checks read.
type Values struct {
	Global struct {
		Registry   string   `yaml:"imageRegistry"`
		TrustedCAs []string `yaml:"trustedCAs"`
	} `yaml:"global"`
	Persistence struct {
		StorageClass string `yaml:"storageClass"`
	} `yaml:"persistence"`
	SecurityContext struct {
		RunAsNonRoot bool `yaml:"runAsNonRoot"`
	} `yaml:"securityContext"`
	Telemetry struct {
		OTLPEndpoint string `yaml:"otlpEndpoint"`
	} `yaml:"telemetry"`
}

type Install struct {
	ID        string   `json:"id"`
	Name      string   `json:"name"`
	Situation string   `json:"situation"`
	From      string   `json:"from"`
	Cluster   Cluster  `json:"cluster"`
	Values    string   `json:"values"`
	Rollout   []Status `json:"rollout"`
}

// Status is one workload as the failed (or finished) rollout left it.
type Status struct {
	Component string `json:"component"`
	Healthy   bool   `json:"healthy"`
	State     string `json:"state"`
	Log       string `json:"log"`
}

const MaxValues = 8000

func tooLong(what string) error {
	return fmt.Errorf("The %s is too long. The limit is %d bytes.", what, MaxValues)
}

func ParseValues(text string) (Values, error) {
	var v Values
	if len(text) > MaxValues {
		return v, tooLong("values file")
	}
	d := yaml.NewDecoder(bytes.NewReader([]byte(text)))
	d.KnownFields(true)
	if err := d.Decode(&v); err != nil && !errors.Is(err, io.EOF) {
		return v, plainError(err, "values file", "global: or persistence:")
	}
	return v, nil
}
