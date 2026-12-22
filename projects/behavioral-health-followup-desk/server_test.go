package main

import (
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func TestAPI(t *testing.T) {
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	ctx := context.Background()
	store, err := open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	if err := store.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	h := (&server{store: store, chat: say("Hi there", nil)}).routes()
	call := func(method, path, body string, want int) string {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		b, _ := io.ReadAll(w.Result().Body)
		if w.Code != want {
			t.Fatalf("%s %s: %d %s", method, path, w.Code, b)
		}
		return string(b)
	}
	ok := `{"reviewer":"Sam Lee","text":"See you Jan 12 at 10:00 AM."}`
	call("POST", "/api/notes/1/approve", `{"reviewer":"","text":"x"}`, 400)
	call("POST", "/api/notes/1/approve", `{"reviewer":"Sam Lee","text":"Take 20 mg. Jan 12 at 10:00 AM"}`, 422)
	call("POST", "/api/notes/1/approve", ok, http.StatusOK)
	call("POST", "/api/notes/1/approve", ok, 409)
	call("POST", "/api/notes/3/approve", `{"reviewer":"Sam Lee","text":"See you Jan 6 at 9:00 AM."}`, 409)
	call("POST", "/api/notes/1/run", `{"sendRaw":true}`, 403)
	call("POST", "/api/changes/simplify-patterns/approve", `{"reviewer":"Sam Lee"}`, 409)
	call("POST", "/api/changes/passive-risk/approve", `{"reviewer":"Sam Lee"}`, 200)
	if got := call("POST", "/api/notes/2/run", `{"body":"Says he wishes he would not wake up.","useModel":true}`, 200); !strings.Contains(got, `"escalated"`) {
		t.Fatal(got)
	}
	rows, err := store.Audit(ctx)
	if err != nil || len(rows) < 4 {
		t.Fatal(rows, err)
	}
	for _, a := range rows {
		if strings.Contains(a.Action, "wake up") || strings.Contains(a.Action, "Marcus") {
			t.Fatal("patient information in the audit log: " + a.Action)
		}
	}
	call("GET", "/health", "", 200)
}
