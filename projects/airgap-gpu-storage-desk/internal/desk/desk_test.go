package desk

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func TestGuidedPath(t *testing.T) {
	for _, c := range Eval() {
		if !c.OK {
			t.Errorf("%s: %s", c.Name, c.Note)
		}
	}
}

func TestLimitReachesManifestAndVolume(t *testing.T) {
	d := New()
	if err := d.Commit("edge-infer", Edit{Claim: "model-weights", QoSMBps: 500}); err != nil {
		t.Fatal(err)
	}
	if got := d.State().Clusters[1]; len(got.Plan) != 1 || got.Plan[0].Call != "ControllerModifyVolume" || len(got.Finds) != 0 {
		t.Fatalf("before sync: %+v %+v", got.Plan, got.Finds)
	}
	if _, err := d.Sync("edge-infer"); err != nil {
		t.Fatal(err)
	}
	y, _ := d.Manifests("edge-infer")
	if !strings.Contains(y, "volumeAttributesClassName: model-weights-limit") {
		t.Fatal(y)
	}
	if f := d.State().Clusters[1].Finds; len(f) != 1 || f[0].Edit != nil {
		t.Fatalf("a limit below need must be reported: %+v", f)
	}
}

func TestAPI(t *testing.T) {
	h := Handler(New(), fstest.MapFS{})
	do := func(method, path, body string) int {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w.Code
	}
	for _, c := range []struct {
		method, path, body string
		want               int
	}{
		{http.MethodGet, "/health", "", 200},
		{http.MethodPost, "/api/sync", `{"cluster":"gpu-train"}`, 409},
		{http.MethodPost, "/api/sync", `{"cluster":"nope"}`, 400},
		{http.MethodPost, "/api/commit", `{"cluster":"gpu-train","edit":{"mtu":1400}}`, 400},
		{http.MethodPost, "/api/snapshot", `{"cluster":"gpu-train","volume":"train-shards"}`, 400},
		{http.MethodGet, "/api/manifests?cluster=gpu-train", "", 200},
	} {
		if got := do(c.method, c.path, c.body); got != c.want {
			t.Errorf("%s %s = %d, want %d", c.method, c.path, got, c.want)
		}
	}
}
