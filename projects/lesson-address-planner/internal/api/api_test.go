package api

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"lessonaddress/internal/pages"
	"lessonaddress/internal/plan"
)

func post(t *testing.T, path string, ask any) *httptest.ResponseRecorder {
	t.Helper()
	body, ok := ask.(string)
	if !ok {
		b, err := json.Marshal(ask)
		if err != nil {
			t.Fatal(err)
		}
		body = string(b)
	}
	w := httptest.NewRecorder()
	Handler(t.TempDir()).ServeHTTP(w, httptest.NewRequest(http.MethodPost, path, strings.NewReader(body)))
	if c := w.Header().Get("Cache-Control"); c != "no-store" {
		t.Errorf("Cache-Control is %q", c)
	}
	return w
}

func run(t *testing.T, ask map[string]any) Reply {
	t.Helper()
	w := post(t, "/api/plan", ask)
	var r Reply
	if err := json.Unmarshal(w.Body.Bytes(), &r); err != nil || w.Code != 200 {
		t.Fatalf("%d %s", w.Code, w.Body)
	}
	return r
}

func TestSampleFromAuditToRollback(t *testing.T) {
	r := run(t, map[string]any{})
	if r.Pages != 73 || r.Now != r.Today || r.Today.Bad == 0 || len(r.Cells) == 0 || r.Cells[0].Head == "" {
		t.Errorf("first look: %d pages, %+v", r.Pages, r.Now)
	}
	r = run(t, map[string]any{"shipped": []string{plan.Canonical}})
	if r.Now.Search != 0 || r.Now.Answers == 0 || r.Differ != 0 {
		t.Errorf("after the first ticket: %+v, %d differ", r.Now, r.Differ)
	}
	r = run(t, map[string]any{"shipped": plan.Names})
	if r.Now != (plan.Totals{}) || r.Differ != 0 {
		t.Errorf("after all tickets: %+v, %d differ", r.Now, r.Differ)
	}
	r = run(t, map[string]any{"shipped": plan.Names, "broken": true})
	if r.Now.Search == 0 || r.Differ == 0 || !strings.Contains(r.Stopped[0], "canonical is") {
		t.Errorf("the bug goes unseen: %+v, %v", r.Now, r.Stopped)
	}
}

func TestAPickMovesTheMainAddress(t *testing.T) {
	pick := "https://learn.example/grade-7-science/photosynthesis"
	r := run(t, map[string]any{"main": []string{pick}, "shipped": plan.Names, "lesson": pick})
	if r.Open != pick || r.Cells[0].Main != pick || r.Now != (plan.Totals{}) {
		t.Errorf("open %s, main %s, %+v", r.Open, r.Cells[0].Main, r.Now)
	}
}

func TestTheExampleFileGivesTheSamePlan(t *testing.T) {
	csv := post(t, "/api/export", map[string]any{"kind": "crawl"}).Body.String()
	a, b := run(t, map[string]any{}), run(t, map[string]any{"csv": csv})
	if a.Today != b.Today || a.Order.Missed != b.Order.Missed || a.Versions != b.Versions {
		t.Errorf("crawled %+v, uploaded %+v", a.Today, b.Today)
	}
}

func TestExports(t *testing.T) {
	list, err := pages.ReadMap(post(t, "/api/export", map[string]any{"kind": "map"}).Body)
	if err != nil || len(list) != 73 {
		t.Errorf("%d addresses, %v", len(list), err)
	}
	in := 0
	for _, p := range list {
		if p.Sitemap {
			in++
		}
	}
	xml := post(t, "/api/export", map[string]any{"kind": "sitemap"}).Body.String()
	if n := strings.Count(xml, "<loc>"); n != in || !strings.Contains(xml, `<xhtml:link rel="alternate" hreflang="es"`) {
		t.Errorf("%d addresses in the sitemap, %d in the map", n, in)
	}
}

func TestBadAsks(t *testing.T) {
	for _, c := range []struct {
		ask  any
		code int
		say  string
	}{
		{"{", 400, "not valid JSON"},
		{map[string]any{"share": 2}, 422, "from 0 to 100%"},
		{map[string]any{"default": " "}, 422, "default language"},
		{map[string]any{"days": map[string]int{"canonical": -1}}, 422, "from 0 to 365"},
		{map[string]any{"shipped": []string{"x"}}, 422, "no ticket"},
		{map[string]any{"csv": "a,b\n1,2"}, 422, "no column"},
		{map[string]any{"csv": strings.Repeat("x", maxBody)}, 413, "8 MB"},
	} {
		if w := post(t, "/api/plan", c.ask); w.Code != c.code || !strings.Contains(w.Body.String(), c.say) {
			t.Errorf("%.40v: %d %s", c.ask, w.Code, w.Body)
		}
	}
}

func TestVisitorsDoNotMix(t *testing.T) {
	h := Handler(t.TempDir())
	var all sync.WaitGroup
	for i := range 12 {
		all.Go(func() {
			body, want := `{}`, false
			if i%2 == 0 {
				body, want = `{"shipped":["canonical","hreflang","sitemap","index","server"]}`, true
			}
			w := httptest.NewRecorder()
			h.ServeHTTP(w, httptest.NewRequest(http.MethodPost, "/api/plan", strings.NewReader(body)))
			var r Reply
			_ = json.Unmarshal(w.Body.Bytes(), &r)
			if r.Pages != 73 || (r.Now.Bad == 0) != want {
				t.Errorf("visitor %d got %+v", i, r.Now)
			}
		})
	}
	all.Wait()
}

func TestFiles(t *testing.T) {
	web := t.TempDir()
	_ = os.Mkdir(filepath.Join(web, "assets"), 0o755)
	_ = os.WriteFile(filepath.Join(web, "index.html"), []byte("page"), 0o644)
	_ = os.WriteFile(filepath.Join(web, "assets", "a.js"), []byte("1"), 0o644)
	h := Handler(web)
	for path, want := range map[string]struct {
		code  int
		cache string
	}{"/": {200, "no-cache"}, "/health": {200, ""}, "/assets/a.js": {200, "public, max-age=31536000, immutable"}, "/assets/b.js": {404, "no-cache"}, "/assets/": {404, ""}, "/no/such/page": {302, "no-cache"}} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(http.MethodGet, path, nil))
		if w.Code != want.code || w.Header().Get("Cache-Control") != want.cache && w.Code != 404 {
			t.Errorf("%s: %d, %q", path, w.Code, w.Header().Get("Cache-Control"))
		}
	}
}
