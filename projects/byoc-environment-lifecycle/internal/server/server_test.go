package server

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func call(s *Server, method, path, body string) (int, map[string]any) {
	w := httptest.NewRecorder()
	s.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	var m map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &m)
	return w.Code, m
}

func TestLifecycleOverHTTP(t *testing.T) {
	s := New("", fstest.MapFS{})
	notes, _ := json.Marshal(map[string]string{"notes": Samples[0].Notes})
	code, v := call(s, "POST", "/api/plan", string(notes))
	if code != 200 {
		t.Fatal(code, v)
	}
	base := "/api/env/" + v["id"].(string)
	hash := v["env"].(map[string]any)["plan"].(map[string]any)["hash"].(string)
	if code, _ = call(s, "POST", base+"/provision", `{"hash":"`+hash+`"}`); code != 409 {
		t.Fatal("no approver", code)
	}
	for _, step := range [][2]string{
		{"/provision", `{"approver":"a","hash":"` + hash + `"}`},
		{"/upgrade", `{"approver":"a","fault":true}`},
		{"/note", `{"kind":"rca"}`},
		{"/note", `{"kind":"security"}`},
		{"/decommission", `{"approver":"a","confirm":"decommission"}`},
	} {
		if code, v = call(s, "POST", base+step[0], step[1]); code != 200 {
			t.Fatal(step[0], code, v)
		}
	}
}

func TestSamplesBehaveAsDescribed(t *testing.T) {
	s := New("", fstest.MapFS{})
	for i, ready := range []bool{true, false, true} {
		notes, _ := json.Marshal(map[string]string{"notes": Samples[i].Notes})
		_, v := call(s, "POST", "/api/plan", string(notes))
		if got := v["env"].(map[string]any)["plan"].(map[string]any)["ready"].(bool); got != ready {
			t.Fatal(Samples[i].ID, got)
		}
	}
}

func TestBadInput(t *testing.T) {
	s := New("", fstest.MapFS{})
	if code, _ := call(s, "POST", "/api/plan", `{}`); code != 422 {
		t.Fatal(code)
	}
	if code, _ := call(s, "POST", "/api/env/nope/provision", `{}`); code != 404 {
		t.Fatal(code)
	}
}
