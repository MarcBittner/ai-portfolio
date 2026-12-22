// Package lab replays common Argo CD sync questions against a simulated cluster.
package lab

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"

	"gopkg.in/yaml.v3"
)

// Application is the part of the argoproj.io/v1alpha1 Application the lab understands.
// Decoding is strict, so a misspelled key such as selfheal is reported instead of ignored.
type Application struct {
	APIVersion string `yaml:"apiVersion"`
	Kind       string `yaml:"kind"`
	Metadata   struct {
		Name      string `yaml:"name"`
		Namespace string `yaml:"namespace"`
	} `yaml:"metadata"`
	Spec struct {
		Project string `yaml:"project"`
		Source  struct {
			RepoURL        string `yaml:"repoURL"`
			Path           string `yaml:"path"`
			TargetRevision string `yaml:"targetRevision"`
		} `yaml:"source"`
		Destination struct {
			Server    string `yaml:"server"`
			Namespace string `yaml:"namespace"`
		} `yaml:"destination"`
		SyncPolicy struct {
			Automated *struct {
				Prune    bool `yaml:"prune"`
				SelfHeal bool `yaml:"selfHeal"`
			} `yaml:"automated"`
			SyncOptions []string `yaml:"syncOptions"`
		} `yaml:"syncPolicy"`
		IgnoreDifferences []IgnoreRule `yaml:"ignoreDifferences"`
	} `yaml:"spec"`
}

type IgnoreRule struct {
	Group        string   `yaml:"group"`
	Kind         string   `yaml:"kind"`
	Name         string   `yaml:"name"`
	JSONPointers []string `yaml:"jsonPointers"`
}

func (a Application) option(want string) bool {
	for _, o := range a.Spec.SyncPolicy.SyncOptions {
		if o == want {
			return true
		}
	}
	return false
}

func (a Application) prune() bool {
	return a.Spec.SyncPolicy.Automated != nil && a.Spec.SyncPolicy.Automated.Prune
}

func (a Application) selfHeal() bool {
	return a.Spec.SyncPolicy.Automated != nil && a.Spec.SyncPolicy.Automated.SelfHeal
}

func ParseApplication(src string) (Application, error) {
	var app Application
	dec := yaml.NewDecoder(strings.NewReader(src))
	dec.KnownFields(true)
	if err := dec.Decode(&app); err != nil {
		return app, fmt.Errorf("Application: %w", err)
	}
	if app.APIVersion != "argoproj.io/v1alpha1" || app.Kind != "Application" {
		return app, errors.New("Application: apiVersion must be argoproj.io/v1alpha1 and kind must be Application")
	}
	if app.Spec.Destination.Namespace == "" {
		return app, errors.New("Application: spec.destination.namespace is required")
	}
	return app, nil
}

// Resource is one manifest, kept as the decoded document.
type Resource map[string]any

func (r Resource) Kind() string { s, _ := r["kind"].(string); return s }

func (r Resource) meta() map[string]any { m, _ := r["metadata"].(map[string]any); return m }

func (r Resource) Name() string { s, _ := r.meta()["name"].(string); return s }

func (r Resource) ID() string { return r.Kind() + "/" + r.Name() }

func (r Resource) Annotation(k string) string {
	a, _ := r.meta()["annotations"].(map[string]any)
	if a == nil || a[k] == nil {
		return ""
	}
	return fmt.Sprint(a[k])
}

const maxResources = 20

func ParseManifests(src string) ([]Resource, error) {
	dec := yaml.NewDecoder(bytes.NewBufferString(src))
	var out []Resource
	seen := map[string]bool{}
	for {
		var doc map[string]any
		err := dec.Decode(&doc)
		if errors.Is(err, io.EOF) {
			return out, nil
		}
		if err != nil {
			return nil, fmt.Errorf("Git manifests: %w", err)
		}
		if doc == nil {
			continue
		}
		if _, err := json.Marshal(doc); err != nil {
			return nil, errors.New("Git manifests: mapping keys must be strings")
		}
		r := Resource(doc)
		if r.Kind() == "" || r.Name() == "" {
			return nil, errors.New("Git manifests: every document needs kind and metadata.name")
		}
		if seen[r.ID()] {
			return nil, fmt.Errorf("Git manifests: %s is declared twice", r.ID())
		}
		seen[r.ID()] = true
		if len(out) == maxResources {
			return nil, fmt.Errorf("Git manifests: at most %d documents", maxResources)
		}
		out = append(out, r)
	}
}
