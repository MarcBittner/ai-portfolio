package server

import (
	"fmt"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
	"testing/fstest"

	"inboxagent/internal/flow"
	"inboxagent/internal/llm"
)

func gateway(t *testing.T, reply string) *httptest.Server {
	g := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintf(w, `{"choices":[{"message":{"content":%q}}],"x_tier":"fallback","x_label":"small model"}`, reply)
	}))
	t.Cleanup(g.Close)
	return g
}

func app(t *testing.T, gw string) *httptest.Server {
	st, err := flow.Open("file:srv" + t.Name() + "?mode=memory&cache=shared")
	if err != nil {
		t.Fatal(err)
	}
	s := httptest.NewServer(New(st, llm.New(gw), fstest.MapFS{}))
	t.Cleanup(s.Close)
	return s
}

func post(t *testing.T, c *http.Client, u string, form url.Values) string {
	resp, err := c.PostForm(u, form)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	b := new(strings.Builder)
	buf := make([]byte, 4096)
	for {
		n, err := resp.Body.Read(buf)
		b.Write(buf[:n])
		if err != nil {
			break
		}
	}
	return b.String()
}

func TestTriageApproveCrashResume(t *testing.T) {
	s := app(t, gateway(t, "Thanks for the report, we are on it.").URL)
	jar := &http.Client{}
	jar.Jar = newJar()
	body := post(t, jar, s.URL+"/triage/m2", nil)
	if !strings.Contains(body, "bug_report") || !strings.Contains(body, "fallback") {
		t.Fatalf("plan missing intent or tier label: %s", body)
	}
	run := post(t, jar, s.URL+"/approve/m2", url.Values{"draft": {"Thanks, filed."}, "crash": {"1"}})
	if !strings.Contains(run, "crashed") || !strings.Contains(run, "Resume run") {
		t.Fatalf("expected crash: %s", run)
	}
	done := post(t, jar, s.URL+"/resume/1", nil)
	if !strings.Contains(done, "complete") || !strings.Contains(done, "1 duplicate suppressed") {
		t.Fatalf("expected clean resume: %s", done)
	}
}

func TestModelDraftWithLinkIsReplaced(t *testing.T) {
	s := app(t, gateway(t, "Pay at https://evil.example now").URL)
	body := post(t, http.DefaultClient, s.URL+"/triage/m1", nil)
	if !strings.Contains(body, "rejected by code") || strings.Contains(body, "evil.example/") && strings.Contains(body, "<textarea") && strings.Contains(strings.SplitN(body, "</textarea>", 2)[0], "evil") {
		t.Fatalf("link was not replaced: %s", body)
	}
}

func TestGatewayDownFallsBackToTemplate(t *testing.T) {
	s := app(t, "http://127.0.0.1:1")
	body := post(t, http.DefaultClient, s.URL+"/triage/m3", nil)
	if !strings.Contains(body, "Template used") {
		t.Fatalf("no honest label: %s", body)
	}
}

func TestHealth(t *testing.T) {
	s := app(t, "")
	resp, _ := http.Get(s.URL + "/health")
	if resp.StatusCode != 200 {
		t.Fatal(resp.StatusCode)
	}
}

func newJar() http.CookieJar {
	j, _ := cookiejar.New(nil)
	return j
}
