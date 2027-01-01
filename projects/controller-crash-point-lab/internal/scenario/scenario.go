// Package scenario turns manifests into a scenario. They are checked with the CustomResourceDefinitions
// that a real cluster would install, by the same code an API server uses.
package scenario

import (
	"bytes"
	"context"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strconv"
	"strings"

	"k8s.io/apiextensions-apiserver/pkg/apis/apiextensions"
	apiextv1 "k8s.io/apiextensions-apiserver/pkg/apis/apiextensions/v1"
	"k8s.io/apiextensions-apiserver/pkg/apiserver/schema"
	"k8s.io/apiextensions-apiserver/pkg/apiserver/schema/cel"
	"k8s.io/apiextensions-apiserver/pkg/apiserver/schema/defaulting"
	"k8s.io/apiextensions-apiserver/pkg/apiserver/schema/pruning"
	"k8s.io/apiextensions-apiserver/pkg/apiserver/validation"
	apivalidation "k8s.io/apimachinery/pkg/api/validation"
	"k8s.io/apimachinery/pkg/util/validation/field"
	celconfig "k8s.io/apiserver/pkg/apis/cel"
	"sigs.k8s.io/yaml"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/lab"
)

// Annotation says what happens to an object when the change begins.
const Annotation = "lab.example.com/then"

// MaxBytes is far more than twelve machines and four clusters need.
const MaxBytes = 32 << 10

//go:embed samples/*.yaml
var samples embed.FS

// Sample returns the manifests of a sample change, or false when there is none of that name.
func Sample(name string) (string, bool) {
	b, err := samples.ReadFile("samples/" + name + ".yaml")
	return string(b), err == nil
}

type kind struct {
	structural *schema.Structural
	schema     validation.SchemaValidator
	rules      *cel.Validator
}

var kinds = func() map[string]kind {
	out := map[string]kind{}
	for _, doc := range bytes.Split(v1alpha1.CRDs, []byte("\n---\n")) {
		var crd apiextv1.CustomResourceDefinition
		if err := yaml.UnmarshalStrict(doc, &crd); err != nil {
			panic(err)
		}
		var props apiextensions.JSONSchemaProps
		if err := apiextv1.Convert_v1_JSONSchemaProps_To_apiextensions_JSONSchemaProps(crd.Spec.Versions[0].Schema.OpenAPIV3Schema, &props, nil); err != nil {
			panic(err)
		}
		s, err := schema.NewStructural(&props)
		if err != nil {
			panic(err)
		}
		v, _, err := validation.NewSchemaValidator(&props)
		if err != nil {
			panic(err)
		}
		out[crd.Spec.Names.Kind] = kind{s, v, cel.NewValidator(s, true, celconfig.PerCallLimit)}
	}
	return out
}()

// admit checks one object as an API server would and returns what is wrong with it.
func admit(k kind, obj map[string]any) field.ErrorList {
	var errs field.ErrorList
	for _, f := range pruning.PruneWithOptions(obj, k.structural, true, schema.UnknownFieldPathOptions{TrackUnknownFieldPaths: true}) {
		errs = append(errs, field.Forbidden(field.NewPath(f), "unknown field"))
	}
	defaulting.Default(obj, k.structural)
	errs = append(errs, validation.ValidateCustomResource(nil, obj, k.schema)...)
	if len(errs) == 0 {
		more, _ := k.rules.Validate(context.Background(), nil, k.structural, obj, nil, celconfig.RuntimeCELCostBudget)
		errs = append(errs, more...)
	}
	return errs
}

// Parse reads manifests. Its error lists every problem it found, one a line, in words a reader can act on.
func Parse(text string) (lab.Scenario, error) {
	var s lab.Scenario
	if len(text) > MaxBytes {
		return s, fmt.Errorf("the manifests are longer than %d KB", MaxBytes>>10)
	}
	var problems []error
	seen := map[string]bool{}
	docs := splitDocs(text)
	if len(docs) > lab.MaxMachines+lab.MaxClusters {
		return s, fmt.Errorf("at most %d Machines and %d TenantClusters", lab.MaxMachines, lab.MaxClusters)
	}
	for i, doc := range docs {
		raw, err := yaml.YAMLToJSONStrict([]byte(doc))
		if err != nil {
			problems = append(problems, fmt.Errorf("document %d is not valid YAML: %s", i+1, strings.TrimPrefix(err.Error(), "yaml: ")))
			continue
		}
		if string(raw) == "null" {
			continue
		}
		where, err := add(&s, raw, seen)
		if err != nil {
			problems = append(problems, fmt.Errorf("document %d%s: %w", i+1, where, err))
		}
	}
	if len(problems) > 0 {
		return s, errors.Join(problems...)
	}
	return s, s.Check()
}

func splitDocs(text string) []string {
	var docs []string
	var cur strings.Builder
	for _, line := range strings.SplitAfter(strings.ReplaceAll(text, "\r\n", "\n"), "\n") {
		if strings.TrimRight(line, " \t\n") == "---" {
			docs = append(docs, cur.String())
			cur.Reset()
			continue
		}
		cur.WriteString(line)
	}
	return append(docs, cur.String())
}

func add(s *lab.Scenario, raw []byte, seen map[string]bool) (where string, err error) {
	var obj map[string]any
	dec := json.NewDecoder(bytes.NewReader(raw))
	if err := dec.Decode(&obj); err != nil && !errors.Is(err, io.EOF) {
		return "", errors.New("a manifest starts with apiVersion and kind")
	}
	normalise(obj)
	kindName, _ := obj["kind"].(string)
	k, ok := kinds[kindName]
	if want := v1alpha1.GroupVersion.String(); !ok || obj["apiVersion"] != want {
		return "", fmt.Errorf("only TenantCluster and Machine of %s are known here", want)
	}
	meta, _ := obj["metadata"].(map[string]any)
	name, _ := meta["name"].(string)
	where = fmt.Sprintf(" (%s %s)", kindName, name)
	if msgs := apivalidation.NameIsDNSSubdomain(name, false); len(msgs) > 0 || len(name) > 30 {
		return where, errors.New("metadata.name must be 1 to 30 lower case letters, digits and hyphens")
	}
	if seen[kindName+"/"+name] {
		return where, errors.New("there are two of that name")
	}
	seen[kindName+"/"+name] = true
	notes, ok := meta["annotations"].(map[string]any)
	if !ok && meta["annotations"] != nil {
		return where, errors.New("metadata.annotations must be a map")
	}
	then, isText := notes[Annotation].(string)
	if _, set := notes[Annotation]; set && !isText {
		return where, fmt.Errorf("the annotation %s must be text", Annotation)
	}
	if errs := admit(k, obj); len(errs) > 0 {
		return where, errors.New(strings.Join(words(errs), "; "))
	}
	clean, err := json.Marshal(obj)
	if err != nil {
		return where, err
	}
	if kindName == "Machine" {
		var m v1alpha1.Machine
		if err := json.Unmarshal(clean, &m); err != nil {
			return where, err
		}
		if m.Spec.ClaimRef != nil || m.Spec.Faulty {
			return where, fmt.Errorf("leave out claimRef and faulty: the controller claims, and the annotation %s: faulty reports a server", Annotation)
		}
		if then != "" && then != "faulty" {
			return where, fmt.Errorf("%s must be \"faulty\" on a Machine", Annotation)
		}
		s.Machines = append(s.Machines, lab.Machine{Name: name, Rack: m.Spec.Rack, Faulty: then == "faulty"})
		return where, nil
	}
	var tc v1alpha1.TenantCluster
	if err := json.Unmarshal(clean, &tc); err != nil {
		return where, err
	}
	c := lab.Cluster{Name: name, Spec: tc.Spec, Then: then}
	if n, ok := strings.CutPrefix(then, "workers="); ok {
		c.Then = "workers"
		if c.Workers, err = strconv.Atoi(n); err != nil || c.Workers < 0 || c.Workers > 7 {
			return where, fmt.Errorf("%s: workers= takes a number from 0 to 7", Annotation)
		}
		if c.Workers == c.Spec.Workers {
			return where, fmt.Errorf("%s: the cluster already has %d workers", Annotation, c.Workers)
		}
	} else if then != "" && then != "delete" && then != "keep" {
		return where, fmt.Errorf("%s must be \"delete\", \"keep\" or \"workers=N\" on a TenantCluster", Annotation)
	}
	s.Clusters = append(s.Clusters, c)
	return where, nil
}

func words(errs field.ErrorList) []string {
	var out []string
	for _, e := range errs {
		out = append(out, e.Error())
	}
	return out
}

// normalise turns whole JSON numbers into int64, as the API server's decoder does.
func normalise(v any) any {
	switch x := v.(type) {
	case map[string]any:
		for k := range x {
			x[k] = normalise(x[k])
		}
	case []any:
		for i := range x {
			x[i] = normalise(x[i])
		}
	case float64:
		if x == float64(int64(x)) {
			return int64(x)
		}
	}
	return v
}
