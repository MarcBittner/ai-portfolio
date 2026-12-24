package preflight

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"strings"

	"gopkg.in/yaml.v3"
)

// Service is what a product team declares to ship a service inside the server bundle.
type Service struct {
	Name         string   `yaml:"name"`
	Images       []string `yaml:"images"`
	BundleImages []string `yaml:"offlineBundleImages"`
	MemoryMi     int      `yaml:"memoryRequestMi"`
	RunAsNonRoot bool     `yaml:"runAsNonRoot"`
	OTel         bool     `yaml:"openTelemetry"`
	Egress       []string `yaml:"requiredEgress"`
	Migrations   []struct {
		Name       string `yaml:"name"`
		Compatible bool   `yaml:"worksWithPreviousRelease"`
	} `yaml:"migrations"`
}

type Gate struct {
	Service string  `json:"service"`
	Pass    bool    `json:"pass"`
	Checks  []Check `json:"checks"`
}

// ReleaseGate checks a service manifest for the things that only break in a customer's cluster.
func ReleaseGate(text string) (Gate, error) {
	if len(text) > MaxValues {
		return Gate{}, fmt.Errorf("manifest is over %d bytes", MaxValues)
	}
	var s Service
	d := yaml.NewDecoder(bytes.NewReader([]byte(text)))
	d.KnownFields(true)
	if err := d.Decode(&s); errors.Is(err, io.EOF) {
		return Gate{}, errors.New("The manifest is empty")
	} else if err != nil {
		return Gate{}, plainError(err, "manifest", "name: or images:")
	}
	if s.Name == "" || len(s.Images) == 0 {
		return Gate{}, fmt.Errorf("manifest needs a name and at least one image")
	}
	g := Gate{Service: s.Name, Pass: true}
	add := func(code, name string, ok bool, good, bad string) {
		detail := good
		if !ok {
			detail, g.Pass = bad, false
		}
		g.Checks = append(g.Checks, Check{code, name, ok, detail})
	}
	bundled := map[string]bool{}
	for _, i := range s.BundleImages {
		bundled[i] = true
	}
	var missing []string
	for _, i := range s.Images {
		if !bundled[i] {
			missing = append(missing, i)
		}
	}
	add("OFFLINE_BUNDLE", "Every image is in the offline bundle", len(missing) == 0, "all images bundled",
		"air-gapped installs cannot pull: "+strings.Join(missing, ", "))
	add("NO_EGRESS", "No call out of the customer's network", len(s.Egress) == 0, "no outbound dependency", "needs: "+strings.Join(s.Egress, ", "))
	add("MEMORY_REQUEST", "Memory request declared", s.MemoryMi > 0, fmt.Sprintf("%d Mi", s.MemoryMi), "no request, so capacity preflight cannot count it")
	add("NON_ROOT", "Runs under restricted pod security", s.RunAsNonRoot, "runs as non-root", "rejected by namespaces that enforce restricted pod security")
	add("OTEL", "Emits OpenTelemetry", s.OTel, "traces and metrics over OTLP", "operators cannot see it with their own tooling")
	var breaking []string
	for _, m := range s.Migrations {
		if !m.Compatible {
			breaking = append(breaking, m.Name)
		}
	}
	add("MIGRATIONS", "Migrations survive a rollback", len(breaking) == 0, "previous release can read the new schema",
		"rollback would break on: "+strings.Join(breaking, ", "))
	return g, nil
}
