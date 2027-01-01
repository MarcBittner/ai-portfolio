package site

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"vacuumhorizon/internal/horizon"
	"vacuumhorizon/internal/lab"
)

type fake struct{ err error }

func (f fake) Phase() (string, int) { return "ready", 1 }
func (f fake) State(context.Context, horizon.Goal) (lab.State, error) {
	return lab.State{Phase: "ready"}, f.err
}
func (f fake) Vacuum(context.Context, horizon.Goal) error { return f.err }
func (f fake) Release(context.Context, string, string, horizon.Goal) (string, error) {
	return "done", f.err
}
func (f fake) Traffic(context.Context) error    { return f.err }
func (f fake) Reset(context.Context, int) error { return f.err }

func ask(l Lab, method, path, body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	Handler(l).ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w
}

func checkBody(t *testing.T, primary, goal string) string {
	t.Helper()
	b, err := json.Marshal(map[string]string{"primary": primary, "goal": goal})
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

func TestRefusalsAndFaultsReachThePageAsPlainText(t *testing.T) {
	for _, path := range []string{"/api/release", "/api/vacuum", "/api/traffic", "/api/reset"} {
		if w := ask(fake{lab.Refusal{Text: "Already gone."}}, "POST", path, "{}"); w.Code != http.StatusConflict || !strings.Contains(w.Body.String(), "Already gone.") {
			t.Errorf("%s refused: %d %s", path, w.Code, w.Body)
		}
		w := ask(fake{errors.New("dial unix /secret/path")}, "POST", path, "{}")
		if w.Code != http.StatusInternalServerError || strings.Contains(w.Body.String(), "secret") {
			t.Errorf("%s fault: %d %s", path, w.Code, w.Body)
		}
		if w := ask(fake{}, "POST", path, "nonsense"); w.Code != http.StatusUnprocessableEntity {
			t.Errorf("%s nonsense: %d", path, w.Code)
		}
	}
}

func TestPastedSnapshot(t *testing.T) {
	example, err := files.ReadFile("web/examples/primary.json")
	if err != nil {
		t.Fatal(err)
	}
	for goal, first := range map[string]string{"space": "replica_b", "freeze": "old_change_feed"} {
		w := ask(fake{}, "POST", "/api/check", checkBody(t, string(example), goal))
		var r horizon.Report
		if err := json.Unmarshal(w.Body.Bytes(), &r); err != nil || w.Code != 200 {
			t.Fatalf("%d %s", w.Code, w.Body)
		}
		if r.Holders[0].Name != first {
			t.Errorf("%s: first is %s, want %s", goal, r.Holders[0].Name, first)
		}
	}
	for _, bad := range []string{"", "DROP TABLE orders", `{"v":2}`} {
		if w := ask(fake{}, "POST", "/api/check", checkBody(t, bad, "space")); w.Code != http.StatusUnprocessableEntity || !strings.Contains(w.Body.String(), "Snapshot of the primary") {
			t.Errorf("%q: %d %s", bad, w.Code, w.Body)
		}
	}
	if w := ask(fake{}, "POST", "/api/check", checkBody(t, strings.Repeat("x", maxBody), "space")); w.Code != http.StatusRequestEntityTooLarge {
		t.Errorf("too large: %d", w.Code)
	}
}

func TestPublicAddresses(t *testing.T) {
	for path, want := range map[string]string{"/": "Vacuum horizon finder", "/app.js": "api/state", "/snapshot.sql": "pg_replication_slots", "/health": `"lab":"ready"`} {
		if w := ask(fake{}, "GET", path, ""); w.Code != 200 || !strings.Contains(w.Body.String(), want) {
			t.Errorf("%s: %d", path, w.Code)
		}
	}
}
