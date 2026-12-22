package server

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func post(h http.Handler, path, body string) *httptest.ResponseRecorder {
	r := httptest.NewRequest("POST", path, strings.NewReader(body))
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w
}

func TestStormRecordsEachEventOnce(t *testing.T) {
	h := New([]byte("x"))
	w := post(h, "/api/storm", `{"session":"s","count":50,"copies":5,"stage":"a"}`)
	if w.Code != 200 || !strings.Contains(w.Body.String(), `"recorded":50`) || !strings.Contains(w.Body.String(), `"duplicates":200`) {
		t.Fatal(w.Code, w.Body.String())
	}
}

func TestBlockedPromotionIs409WithReason(t *testing.T) {
	h := New([]byte("x"))
	w := post(h, "/api/promote", `{"session":"s","freight":"fr-101","stage":"prod"}`)
	if w.Code != 409 || !strings.Contains(w.Body.String(), "never been through pre-prod") {
		t.Fatal(w.Code, w.Body.String())
	}
}

func TestSessionsAreIsolated(t *testing.T) {
	h := New([]byte("x"))
	post(h, "/api/promote", `{"session":"a","freight":"fr-100","stage":"pre-prod"}`)
	r := httptest.NewRequest("GET", "/api/state?session=b", nil)
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if !strings.Contains(w.Body.String(), `"current":"fr-099"`) || strings.Contains(w.Body.String(), `"current":"fr-100"`) {
		t.Fatal(w.Body.String())
	}
}

func TestRegionOnTheWrongCloudIsRefused(t *testing.T) {
	h := New([]byte("x"))
	w := post(h, "/api/clusters", `{"session":"s","tenant":"acme-research","name":"launch-test","cloud":"gcp","region":"us-east-1","size":"small","env":"prod"}`)
	if w.Code != 409 || !strings.Contains(w.Body.String(), "does not exist on gcp") {
		t.Fatal(w.Code, w.Body.String())
	}
}
