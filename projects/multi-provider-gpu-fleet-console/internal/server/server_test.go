package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"

	"multi-provider-gpu-fleet-console/internal/assist"
)

func TestGuidedPathOverHTTP(t *testing.T) {
	h := New(assist.Model{}, fstest.MapFS{"index.html": {Data: []byte("ok")}}).Handler()
	var cookies []*http.Cookie
	call := func(method, path, token, body string, want int) map[string]any {
		t.Helper()
		r := httptest.NewRequest(method, path, strings.NewReader(body))
		if token != "" {
			r.Header.Set("authorization", "Bearer "+token)
		}
		for _, c := range cookies {
			r.AddCookie(c)
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != want {
			t.Fatalf("%s %s = %d %s", method, path, w.Code, w.Body)
		}
		if c := w.Result().Cookies(); len(c) > 0 {
			cookies = c
		}
		var out map[string]any
		_ = json.Unmarshal(w.Body.Bytes(), &out)
		return out
	}
	sign := func(who string) string {
		return call("POST", "/api/signin", "", `{"person":"`+who+`"}`, 200)["token"].(string)
	}
	priya, dana, omar := sign("priya"), sign("dana"), sign("omar")
	job := `{"gpu":"H100","count":16,"hours":8,"dataset":"speech-corpus"}`

	call("GET", "/health", "", "", 200)
	call("GET", "/api/state", "", "", 401)
	call("GET", "/api/state", "forged.token", "", 401)
	call("GET", "/api/state", priya, "", 200)
	call("POST", "/api/offers", dana, "", 403)
	call("POST", "/api/offers", priya, "", 200)
	call("POST", "/api/ask", priya, `{"text":"16 H100s for 8 hours on speech-corpus"}`, 200)
	call("POST", "/api/ask", dana, `{"text":"16 H100s"}`, 403)
	call("POST", "/api/jobs", priya, job, 409)
	call("POST", "/api/recover", priya, job, 200)
	call("POST", "/api/jobs", priya, job, 200)
	call("GET", "/api/clusters/quartz-serving", priya, "", 404)
	call("GET", "/api/clusters/quartz-serving", omar, "", 200)
	call("POST", "/api/alerts/page-hyperscaler-central-n3/update", priya, "", 200)
	call("POST", "/api/alerts/page-hyperscaler-central-n3/cordon", priya, "", 200)
}
