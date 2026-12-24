package server

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"ciupgrade/internal/llm"
)

func chat(text string, err error) llm.Chat {
	return func(context.Context, string, string, string, int) (llm.Reply, error) {
		return llm.Reply{Text: text, Tier: "free", Label: "test model"}, err
	}
}

func call(h http.Handler, method, path, body string) (int, string) {
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w.Code, w.Body.String()
}

func TestRoutes(t *testing.T) {
	h := New(chat("", llm.ErrOff))
	for _, c := range []struct {
		method, path, body string
		code               int
		want               string
	}{
		{"GET", "/health", "", 200, "ok"},
		{"GET", "/", "", 200, "upgrade preflight"},
		{"GET", "/api/installs", "", 200, "regulated"},
		{"POST", "/api/run", `{"install":"regulated"}`, 200, "UPGRADE_PATH"},
		{"POST", "/api/run", `{"install":"healthy"}`, 200, `"findings":[]`},
		{"POST", "/api/run", `{"install":"nobody"}`, 404, "unknown"},
		{"POST", "/api/run", `{"install":"healthy","values":"bogus: 1"}`, 422, "values file"},
		{"POST", "/api/note", `{"install":"regulated"}`, 200, `"tier":"offline"`},
		{"POST", "/api/gate", `{"manifest":"name: x\nimages: [x:1]"}`, 200, `"pass":false`},
		{"GET", "/api/eval", "", 200, `"pass":true`},
	} {
		code, body := call(h, c.method, c.path, c.body)
		if code != c.code || !strings.Contains(body, c.want) {
			t.Errorf("%s %s: %d %.200s", c.method, c.path, code, body)
		}
	}
}

func TestNoteRejectsInventedNumbers(t *testing.T) {
	_, body := call(New(chat("Restart all 9999 pods.", nil)), "POST", "/api/note", `{"install":"regulated"}`)
	if !strings.Contains(body, `"tier":"offline"`) || strings.Contains(body, "9999") {
		t.Fatal(body)
	}
	_, body = call(New(chat("Upgrade through the required stop first.", nil)), "POST", "/api/note", `{"install":"regulated"}`)
	if !strings.Contains(body, `"tier":"free"`) {
		t.Fatal(body)
	}
}

type result struct {
	Status, Headline, Verdict, Bundle, FixedValues string
	Checks                                         []struct{ OK bool }
	Before                                         []struct{ Code, Title, Action string }
}

func check(t *testing.T, install, values string) result {
	t.Helper()
	body := map[string]string{"install": install}
	if values != "" {
		body["values"] = values
	}
	b, _ := json.Marshal(body)
	code, out := call(New(chat("", llm.ErrOff)), "POST", "/api/run", string(b))
	var r result
	if err := json.Unmarshal([]byte(out), &r); err != nil || code != 200 {
		t.Fatal(code, out, err)
	}
	return r
}

func TestUnexplainedIsNotCountedAsARootCause(t *testing.T) {
	r := check(t, "unexplained", "")
	if r.Headline != "0 root causes, 1 unexplained" || strings.Contains(r.Bundle, "OOM") || !strings.Contains(r.Bundle, "Unexplained failures\n- scheduler") {
		t.Fatalf("%q\n%s", r.Headline, r.Bundle)
	}
	if h := check(t, "regulated", "").Headline; h != "3 root causes" {
		t.Fatal(h)
	}
}

func TestEditingValuesDoesNotClearAnUnexplainedFailure(t *testing.T) {
	r := check(t, "unexplained", check(t, "unexplained", "").FixedValues+"\n")
	if r.Status != "blocked" || !strings.Contains(r.Verdict, "still unexplained") {
		t.Fatalf("%q %q", r.Status, r.Verdict)
	}
}

func TestFixedValuesSayWhatWasCleared(t *testing.T) {
	r := check(t, "regulated", check(t, "regulated", "").FixedValues)
	pass := 0
	for _, c := range r.Checks {
		if c.OK {
			pass++
		}
	}
	if pass != 7 || !strings.HasPrefix(r.Verdict, "Cleared: Object store TLS, OpenTelemetry endpoint. Still needs a person: Upgrade to 4.7 first") ||
		!strings.Contains(r.Verdict, "Take a database backup") {
		t.Fatalf("%d pass: %q", pass, r.Verdict)
	}
	if v := check(t, "healthy", "global:\n  imageRegistry: registry.internal/ci\n").Verdict; !strings.Contains(v, "Fix in the values file: ") || strings.Contains(v, "Cleared") {
		t.Fatal(v)
	}
}

func TestBackupIsNamedBeforeTheUpgradeWhateverTheModelSays(t *testing.T) {
	b := check(t, "regulated", "").Before
	if len(b) != 1 || b[0].Code != "DB_BACKUP" {
		t.Fatal(b)
	}
	for _, c := range []llm.Chat{chat("", llm.ErrOff), chat("Upgrade through the required stop first.", nil)} {
		if _, body := call(New(c), "POST", "/api/note", `{"install":"regulated"}`); !strings.Contains(body, "Before you start: Take a database backup") {
			t.Error(body)
		}
	}
}

func TestNoteRejectsAnInventedRisk(t *testing.T) {
	_, body := call(New(chat("Fix the endpoint to prevent telemetry data leakage.", nil)), "POST", "/api/note", `{"install":"regulated"}`)
	if !strings.Contains(body, `"tier":"offline"`) || strings.Contains(body, "leakage") {
		t.Fatal(body)
	}
}

func TestNoteRejectsADigitTakenFromAVersion(t *testing.T) {
	_, body := call(New(chat("Restart 8 pods.", nil)), "POST", "/api/note", `{"install":"regulated"}`)
	if !strings.Contains(body, `"tier":"offline"`) {
		t.Fatal(body)
	}
}

func TestModelIsNotAskedToFixAHealthyCluster(t *testing.T) {
	_, body := call(New(chat("Restart the api first.", nil)), "POST", "/api/note", `{"install":"healthy"}`)
	if strings.Contains(body, "Restart") || !strings.Contains(body, "No workload is failing") {
		t.Fatal(body)
	}
}

func TestOversizedRequestSaysSo(t *testing.T) {
	big := strings.Repeat("a", 70<<10)
	for path, body := range map[string]string{"/api/run": `{"install":"healthy","values":"` + big + `"}`, "/api/gate": `{"manifest":"` + big + `"}`} {
		code, out := call(New(chat("", llm.ErrOff)), "POST", path, body)
		if code != 422 || !strings.Contains(out, "too long") {
			t.Errorf("%s: %d %s", path, code, out)
		}
	}
}
