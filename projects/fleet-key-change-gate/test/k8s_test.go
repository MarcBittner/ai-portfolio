package test

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"

	"google.golang.org/protobuf/encoding/protojson"
	"google.golang.org/protobuf/proto"
	security "istio.io/api/security/v1"
	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	netv1 "k8s.io/api/networking/v1"
	policyv1 "k8s.io/api/policy/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"sigs.k8s.io/yaml"
)

type meshObject struct {
	metav1.TypeMeta   `json:",inline"`
	metav1.ObjectMeta `json:"metadata"`
	Spec              json.RawMessage `json:"spec"`
}

// Every manifest is decoded strictly into the published types: an unknown or misspelt field fails.
func TestManifests(t *testing.T) {
	kinds := map[string]any{
		"v1/ServiceAccount": &corev1.ServiceAccount{}, "v1/Service": &corev1.Service{}, "v1/PersistentVolumeClaim": &corev1.PersistentVolumeClaim{},
		"apps/v1/Deployment": &appsv1.Deployment{}, "policy/v1/PodDisruptionBudget": &policyv1.PodDisruptionBudget{},
		"networking.k8s.io/v1/NetworkPolicy": &netv1.NetworkPolicy{},
	}
	peer, authz := &security.PeerAuthentication{}, &security.AuthorizationPolicy{}
	mesh := map[string]proto.Message{"security.istio.io/v1/PeerAuthentication": peer, "security.istio.io/v1/AuthorizationPolicy": authz}
	seen := 0
	for _, f := range []string{"gateway.yaml", "mesh.yaml"} {
		b, err := os.ReadFile(filepath.Join(root(), "infra/k8s", f))
		if err != nil {
			t.Fatal(err)
		}
		for _, doc := range bytes.Split(b, []byte("\n---\n")) {
			var tm metav1.TypeMeta
			if err := yaml.Unmarshal(doc, &tm); err != nil {
				t.Fatal(err)
			}
			id := tm.APIVersion + "/" + tm.Kind
			seen++
			if into, ok := kinds[id]; ok {
				if err := yaml.UnmarshalStrict(doc, into); err != nil {
					t.Errorf("%s: %v", id, err)
				}
				continue
			}
			spec, ok := mesh[id]
			if !ok {
				t.Errorf("%s: no type for it", id)
				continue
			}
			var o meshObject
			if err := yaml.UnmarshalStrict(doc, &o); err != nil {
				t.Errorf("%s: %v", id, err)
			}
			if err := protojson.Unmarshal(o.Spec, spec); err != nil {
				t.Errorf("%s: %v", id, err)
			}
		}
	}
	if seen != len(kinds)+len(mesh) {
		t.Fatalf("%d manifests, want %d", seen, len(kinds)+len(mesh))
	}

	d := kinds["apps/v1/Deployment"].(*appsv1.Deployment)
	labels := d.Spec.Template.Labels
	covers := func(what string, sel map[string]string) {
		for k, v := range sel {
			if labels[k] != v {
				t.Errorf("%s does not select the gateway pods", what)
			}
		}
		if len(sel) == 0 {
			t.Errorf("%s selects everything", what)
		}
	}
	covers("the deployment", d.Spec.Selector.MatchLabels)
	covers("the service", kinds["v1/Service"].(*corev1.Service).Spec.Selector)
	covers("the disruption budget", kinds["policy/v1/PodDisruptionBudget"].(*policyv1.PodDisruptionBudget).Spec.Selector.MatchLabels)
	covers("the network policy", kinds["networking.k8s.io/v1/NetworkPolicy"].(*netv1.NetworkPolicy).Spec.PodSelector.MatchLabels)
	covers("peer authentication", peer.Selector.MatchLabels)
	covers("the authorization policy", authz.Selector.MatchLabels)
	if peer.Mtls.Mode != security.PeerAuthentication_MutualTLS_STRICT {
		t.Error("mutual TLS is not strict")
	}
	if authz.Action != security.AuthorizationPolicy_ALLOW || len(authz.Rules) != 2 {
		t.Error("the authorization policy is not the short allow list")
	}
	for _, r := range authz.Rules {
		if len(r.From) == 0 || len(r.From[0].Source.Principals) == 0 || len(r.To) == 0 || len(r.To[0].Operation.Paths) == 0 {
			t.Error("a rule without a caller or without paths")
		}
	}
}
