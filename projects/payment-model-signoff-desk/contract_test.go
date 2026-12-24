package main

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"

	"github.com/vektah/gqlparser/v2"
	"github.com/vektah/gqlparser/v2/ast"

	"signoffdesk/store"
)

func operations(t *testing.T) string {
	t.Helper()
	b, err := os.ReadFile("web/src/operations.graphql")
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

// Every request the screens can send is checked against the schema the server answers with.
func TestScreensOnlyAskForWhatTheSchemaHas(t *testing.T) {
	text, err := os.ReadFile("graph/schema.graphqls")
	if err != nil {
		t.Fatal(err)
	}
	schema := gqlparser.MustLoadSchema(&ast.Source{Input: string(text)})
	doc, errs := gqlparser.LoadQuery(schema, operations(t))
	if errs != nil {
		t.Fatal(errs)
	}
	if len(doc.Operations) != 9 {
		t.Errorf("%d operations", len(doc.Operations))
	}
	if _, errs := gqlparser.LoadQuery(schema, strings.Replace(operations(t), "seenRevision: $seenRevision", "revision: $seenRevision", 1)); errs == nil {
		t.Error("a renamed argument went unnoticed")
	}
}

type client struct {
	t    *testing.T
	url  string
	room string
	ops  string
}

func start(t *testing.T) client {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Fatal("set DATABASE_URL to a PostgreSQL database")
	}
	s, err := store.Open(context.Background(), url)
	if err != nil {
		t.Fatal(err)
	}
	dist := t.TempDir()
	if err := os.WriteFile(dist+"/index.html", []byte("<title>desk</title>"), 0o600); err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(handler(s, dist))
	t.Cleanup(func() { srv.Close(); s.Close() })
	c := client{t, srv.URL, "apitest" + strings.ToLower(strings.ReplaceAll(t.Name(), "_", ""))[:8], operations(t)}
	c.call("ResetSampleData", nil)
	return c
}

func (c client) raw(room, body string) (int, string) {
	c.t.Helper()
	req, _ := http.NewRequest("POST", c.url+"/graphql", strings.NewReader(body))
	req.Header.Set("Content-Type", "application/json")
	if room != "" {
		req.Header.Set("X-Room", room)
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		c.t.Fatal(err)
	}
	defer res.Body.Close()
	b, _ := io.ReadAll(res.Body)
	return res.StatusCode, string(b)
}

func (c client) call(op string, vars map[string]any) map[string]any {
	c.t.Helper()
	var b bytes.Buffer
	_ = json.NewEncoder(&b).Encode(map[string]any{"operationName": op, "query": c.ops, "variables": vars})
	code, text := c.raw(c.room, b.String())
	var out struct {
		Data   map[string]any
		Errors []any
	}
	if err := json.Unmarshal([]byte(text), &out); err != nil || code != 200 || len(out.Errors) > 0 {
		c.t.Fatalf("%s: %d %s", op, code, text)
	}
	return out.Data
}

func (c client) plan() (string, map[string]any) {
	id := c.call("PlanList", nil)["plans"].([]any)[0].(map[string]any)["id"].(string)
	return id, c.call("OnePlan", map[string]any{"id": id})["plan"].(map[string]any)
}

func find(p map[string]any, list, key, want string) map[string]any {
	for _, x := range p[list].([]any) {
		if m := x.(map[string]any); m[key] == want {
			return m
		}
	}
	return nil
}

func TestPreviewSavesNothing(t *testing.T) {
	c := start(t)
	id, before := c.plan()
	im := c.call("ChangeImpact", map[string]any{"planId": id, "questionId": "perf_start", "value": "2027-10-01"})["changeImpact"].(map[string]any)
	if im["closest"].(map[string]any)["value"] != "2027-12-15" {
		t.Errorf("%v", im["closest"])
	}
	if _, after := c.plan(); after["revision"] != before["revision"] {
		t.Error("the preview changed the plan")
	}
}

func TestConflictIsAnAnswerNotAnError(t *testing.T) {
	c := start(t)
	id, p := c.plan()
	rev := find(find(p, "sections", "sectionId", "payment"), "answers", "questionId", "first_payment")["revision"]
	vars := func(v string) map[string]any {
		return map[string]any{"planId": id, "questionId": "first_payment", "value": v, "expectedRevision": rev, "as": "Model lead"}
	}
	c.call("SaveAnswer", vars("2028-03-01"))
	got := c.call("SaveAnswer", vars("2028-04-01"))["saveAnswer"].(map[string]any)
	if got["__typename"] != "AnswerConflict" || got["theirs"] != "March 1, 2028" || got["yours"] != "April 1, 2028" || got["changedBy"] != "Model lead" {
		t.Errorf("%v", got)
	}
	bad := vars("2028-02-30")
	if got := c.call("SaveAnswer", bad)["saveAnswer"].(map[string]any); got["__typename"] != "InvalidAnswer" {
		t.Errorf("%v", got)
	}
}

func TestBadRequestsGetPlainAnswers(t *testing.T) {
	c := start(t)
	if code, _ := c.raw("", `{"query":"{plans{id}}"}`); code != 422 {
		t.Errorf("no room: %d", code)
	}
	if code, _ := c.raw("../../etc", `{"query":"{plans{id}}"}`); code != 422 {
		t.Errorf("odd room: %d", code)
	}
	if code, _ := c.raw(c.room, `{"query":"`+strings.Repeat("x", maxBody)+`"}`); code < 400 || code >= 500 {
		t.Errorf("huge body: %d", code)
	}
	if _, text := c.raw(c.room, `{"query":"mutation{signOff(planId:\"999999\",sectionId:\"payment\",seenRevision:1){__typename}}"}`); !strings.Contains(text, "no longer here") {
		t.Errorf("missing plan: %s", text)
	}
	for path, want := range map[string]int{"/health": 200, "/": 200, "/assets/none.js": 404, "/any/old/page": 200} {
		res, err := http.Get(c.url + path)
		if err != nil {
			t.Fatal(err)
		}
		res.Body.Close()
		if res.StatusCode != want {
			t.Errorf("%s: %d", path, res.StatusCode)
		}
	}
}
