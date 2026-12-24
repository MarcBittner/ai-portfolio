// Reads {original, target, live} cases and answers with the real Argo CD diff and the real
// three-way patch that kubectl apply computes.
package main

import (
	"context"
	"encoding/json"
	"os"
	"strings"

	"github.com/argoproj/argo-cd/gitops-engine/v3/pkg/diff"
	jsonpatch "gopkg.in/evanphx/json-patch.v4"
	"k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"k8s.io/apimachinery/pkg/util/jsonmergepatch"
	"k8s.io/apimachinery/pkg/util/strategicpatch"
	"k8s.io/client-go/kubernetes/scheme"
)

type testCase struct {
	Name      string         `json:"name"`
	Original  map[string]any `json:"original"`
	Target    map[string]any `json:"target"`
	Live      map[string]any `json:"live"`
	OutOfSync bool           `json:"outOfSync"`
	Applied   map[string]any `json:"applied"`
}

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}

func apply(c testCase) map[string]any {
	o, t, l := must(json.Marshal(c.Original)), must(json.Marshal(c.Target)), must(json.Marshal(c.Live))
	gvk := (&unstructured.Unstructured{Object: c.Target}).GroupVersionKind()
	var merged []byte
	if obj, err := scheme.Scheme.New(gvk); err == nil {
		meta := must(strategicpatch.NewPatchMetaFromStruct(obj))
		patch := must(strategicpatch.CreateThreeWayMergePatch(o, t, l, meta, true))
		merged = must(strategicpatch.StrategicMergePatchUsingLookupPatchMeta(l, patch, meta))
	} else {
		patch := must(jsonmergepatch.CreateThreeWayJSONMergePatch(o, t, l))
		merged = must(jsonpatch.MergePatch(l, patch))
	}
	var out map[string]any
	if err := json.Unmarshal(merged, &out); err != nil {
		panic(err)
	}
	return out
}

func main() {
	var cases []testCase
	if err := json.NewDecoder(os.Stdin).Decode(&cases); err != nil {
		panic(err)
	}
	kept := []testCase{}
	for _, c := range cases {
		c.Applied = apply(c)
		// The client library leaves its own directives in items it creates; the API server drops them.
		if strings.Contains(string(must(json.Marshal(c.Applied))), `"$`) {
			continue
		}
		live := (&unstructured.Unstructured{Object: c.Live}).DeepCopy()
		anns := live.GetAnnotations()
		if anns == nil {
			anns = map[string]string{}
		}
		anns["kubectl.kubernetes.io/last-applied-configuration"] = string(must(json.Marshal(c.Original)))
		live.SetAnnotations(anns)
		target := (&unstructured.Unstructured{Object: c.Target}).DeepCopy()
		c.OutOfSync = must(diff.Diff(context.Background(), target, live)).Modified
		if kept = append(kept, c); len(kept) == 200 {
			break
		}
	}
	if err := json.NewEncoder(os.Stdout).Encode(kept); err != nil {
		panic(err)
	}
}
