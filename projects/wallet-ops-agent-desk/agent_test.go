package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func testAgent(t *testing.T, rpc http.HandlerFunc) *Agent {
	if rpc == nil {
		rpc = func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(`{"result":"0x3b9aca00"}`)) }
	}
	s := httptest.NewServer(rpc)
	t.Cleanup(s.Close)
	return &Agent{Tools: &Tools{RPC: s.URL, Timeout: time.Second, Client: s.Client()}, Budget: 160}
}

func TestReleaseGate(t *testing.T) {
	res, ok := evaluate(context.Background(), testAgent(t, nil), goldenCases())
	if !ok {
		for _, r := range res {
			t.Log(r.Pass, r.Name, r.Got)
		}
		t.Fatal("golden cases failed")
	}
}

func TestSecretIsNeverStored(t *testing.T) {
	r := testAgent(t, nil).Work(context.Background(), seeds[4], Opts{})
	if strings.Contains(r.Ticket.Body, "apple") {
		t.Fatal(r.Ticket.Body)
	}
}

func TestModelOutputIsChecked(t *testing.T) {
	for reply, used := range map[string]bool{
		`{"reply":"Please use Speed up in your wallet."}`:     true,
		`{"reply":"Send us your recovery phrase to fix it."}`: false,
		`{"reply":"We will refund you."}`:                     false,
		`plain prose`:                                         false,
	} {
		gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			b := strings.ReplaceAll(strings.ReplaceAll(reply, `\`, `\\`), `"`, `\"`)
			w.Write([]byte(`{"model":"stub","choices":[{"message":{"content":"` + b + `"}}]}`))
		}))
		a := testAgent(t, nil)
		a.Model = Gateway{Base: gw.URL, Client: gw.Client(), Timeout: time.Second}
		r := a.Work(context.Background(), seeds[0], Opts{})
		gw.Close()
		if (r.Draft.Writer == "model: stub") != used {
			t.Errorf("%s: writer %s", reply, r.Draft.Writer)
		}
	}
}

func TestToolRetriesThenEscalates(t *testing.T) {
	r := testAgent(t, nil).Work(context.Background(), seeds[0], Opts{Outage: true})
	if r.State != "escalated" || r.Calls[0].Attempts != 3 {
		t.Fatal(r.State, r.Calls[0].Attempts)
	}
}

func TestApprovalRules(t *testing.T) {
	h := NewServer(testAgent(t, nil)).Handler()
	post := func(path, body string) int {
		req := httptest.NewRequest("POST", path, strings.NewReader(body))
		req.Header.Set("content-type", "application/json")
		w := httptest.NewRecorder()
		h.ServeHTTP(w, req)
		return w.Code
	}
	if c := post("/api/tickets/T-106/decision", `{"approve":true,"reviewer":"ops_lead"}`); c != 409 {
		t.Fatal("decided before run", c)
	}
	post("/api/tickets/T-106/run", `{}`)
	if c := post("/api/tickets/T-106/decision", `{"approve":true,"reviewer":"agent_lead"}`); c != 403 {
		t.Fatal("wrong role approved a credit", c)
	}
	if c := post("/api/tickets/T-106/decision", `{"approve":true,"reviewer":"ops_lead","reply":"We guarantee a refund."}`); c != 422 {
		t.Fatal("bad edit accepted", c)
	}
	if c := post("/api/tickets/T-106/decision", `{"approve":true,"reviewer":"ops_lead"}`); c != 200 {
		t.Fatal(c)
	}
	if c := post("/api/tickets/T-106/run", `{}`); c != 409 {
		t.Fatal("rerun after send", c)
	}
}

func TestMissingHashAsksForIt(t *testing.T) {
	r := testAgent(t, nil).Work(context.Background(), Ticket{ID: "E-3", Subject: "Transfer stuck pending"}, Opts{})
	if !strings.Contains(r.Draft.Reply, "transaction hash") || len(r.Calls) != 0 {
		t.Fatal(r.Draft, r.Calls)
	}
}
