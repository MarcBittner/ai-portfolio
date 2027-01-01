package scenario

import (
	"context"
	"os"
	"strings"
	"testing"

	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/envtest"
	"sigs.k8s.io/yaml"
)

const machine = "\n---\napiVersion: metal.example.com/v1alpha1\nkind: Machine\nmetadata: {name: m01}\nspec: {rack: r1}\n"

func cluster(spec string) string {
	return "apiVersion: metal.example.com/v1alpha1\nkind: TenantCluster\nmetadata: {name: one}\nspec: " + spec
}

func TestSamplesParse(t *testing.T) {
	for _, n := range []string{"handover", "shrink", "repair"} {
		text, ok := Sample(n)
		if !ok {
			t.Fatalf("no sample %s", n)
		}
		if _, err := Parse(text); err != nil {
			t.Errorf("%s: %v", n, err)
		}
	}
	if _, ok := Sample("../scenario"); ok {
		t.Error("a name must not leave the samples folder")
	}
}

// refusedByTheSchema holds specs that both this package and an API server must refuse.
var refusedByTheSchema = map[string]string{
	"{customer: a, version: v1.36, controlPlanes: 2}":             "must be 1, 3 or 5",
	"{customer: a, version: v1.36, controlPlanes: 7}":             "should be less than or equal to 5",
	"{customer: a, version: v1.36, controlPlanes: three}":         "must be of type integer",
	"{customer: a, version: v1.36, controlPlanes: 1.5}":           "must be of type integer",
	"{customer: A B, version: v1.36, controlPlanes: 1}":           "customer",
	"{customer: a, version: latest, controlPlanes: 1}":            "version",
	"{customer: a, version: v1.36}":                               "controlPlanes: Required",
	"{customer: a, version: v1.36, controlPlanes: 1, workers: 9}": "less than or equal to 7",
}

func TestRefusals(t *testing.T) {
	cases := map[string]string{
		"":                                "at least one Machine",
		"- a\n- b":                        "apiVersion and kind",
		"just text":                       "apiVersion and kind",
		"a: [":                            "not valid YAML",
		"a: 1\na: 2":                      "not valid YAML",
		"kind: Secret":                    "only TenantCluster and Machine",
		strings.Repeat("x", MaxBytes+1):   "longer than 32 KB",
		strings.Repeat("a: 1\n---\n", 40): "at most 12 Machines",
		cluster("{customer: a, version: v1.36, controlPlanes: 1, gpu: 8}"): "unknown field",
		cluster("{customer: a, version: v1.36, controlPlanes: 1}"):         "at least one Machine",
		machine + machine: "two of that name",
		strings.Replace(machine, "{rack: r1}", "{rack: r1, faulty: true}", 1):               "leave out claimRef and faulty",
		strings.Replace(machine, "{name: m01}", "{name: ../etc}", 1):                        "metadata.name",
		strings.Replace(machine, "{name: m01}", "[m01]", 1):                                 "metadata.name",
		strings.Replace(machine, "m01}", "m01, annotations: [1]}", 1):                       "must be a map",
		strings.Replace(machine, "m01}", "m01, annotations: {"+Annotation+": explode}}", 1): "must be \"faulty\"",
	}
	for spec, want := range refusedByTheSchema {
		cases[cluster(spec)+machine] = want
	}
	for then, want := range map[string]string{"workers=x": "0 to 7", "workers=0": "already has 0", "burn": "must be \"delete\"", "keep": "nothing changes", "delete": ""} {
		text := strings.Replace(cluster("{customer: a, version: v1.36, controlPlanes: 1}")+machine, "one}", "one, annotations: {"+Annotation+": "+then+"}}", 1)
		cases[text] = want
	}
	for text, want := range cases {
		_, err := Parse(text)
		if want == "" && err != nil || want != "" && (err == nil || !strings.Contains(err.Error(), want)) {
			t.Errorf("%.120q:\n got %v\nwant %q", text, err, want)
		}
	}
}

func TestAnAPIServerRefusesTheSameSpecs(t *testing.T) {
	if os.Getenv("KUBEBUILDER_ASSETS") == "" {
		t.Skip("KUBEBUILDER_ASSETS is not set, so there is no API server to compare with")
	}
	env := &envtest.Environment{CRDDirectoryPaths: []string{"../../api/v1alpha1/crds.yaml"}, ErrorIfCRDPathMissing: true}
	cfg, err := env.Start()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = env.Stop() })
	c, err := client.New(cfg, client.Options{})
	if err != nil {
		t.Fatal(err)
	}
	create := func(spec string) error {
		var o metav1.Unstructured
		if err := yaml.Unmarshal([]byte(cluster(spec)), &o.Object); err != nil {
			t.Fatal(err)
		}
		o.SetNamespace("default")
		return c.Create(context.Background(), &o)
	}
	for spec, want := range refusedByTheSchema {
		if err := create(spec); err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%s: the API server says %v, wanted %q", spec, err, want)
		}
	}
	if err := create("{customer: a, version: v1.36, controlPlanes: 3}"); err != nil {
		t.Error(err)
	}
}
