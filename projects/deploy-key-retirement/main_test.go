package main

import (
	"crypto/rand"
	"crypto/rsa"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

var shared = newApp()

func do(t *testing.T, session string, q request) view {
	t.Helper()
	s, ok := shared.act(session, q)
	if !ok {
		t.Fatalf("refused %+v", q)
	}
	for _, v := range s.Pipelines {
		if v.ID == q.Pipeline {
			return v
		}
	}
	t.Fatal("pipeline missing")
	return view{}
}

func walk(t *testing.T, session, id string, window int, wildcard bool) view {
	do(t, session, request{Pipeline: id, Action: "plan", Window: window, Wildcard: wildcard})
	do(t, session, request{Pipeline: id, Action: "replay"})
	do(t, session, request{Pipeline: id, Action: "attack"})
	return do(t, session, request{Pipeline: id, Action: "retire"})
}

func TestShortWindowBreaksTheQuarterlyJobAndBlocksDeletion(t *testing.T) {
	v := walk(t, "a", "closing-docs", 30, false)
	if v.Retired || len(v.Blockers) != 1 || !strings.Contains(v.Blockers[0], "rds:CreateDBSnapshot") {
		t.Fatalf("retired=%v blockers=%v", v.Retired, v.Blockers)
	}
}

func TestEveryPipelineRetiresWithAFullWindow(t *testing.T) {
	for _, p := range pipelines {
		v := walk(t, "b", p.ID, 90, false)
		if !v.Retired {
			t.Fatalf("%s: %v", p.ID, v.Blockers)
		}
		if msg := do(t, "b", request{Pipeline: p.ID, Action: "oldkey"}).Message; !strings.HasPrefix(msg, "Refused") {
			t.Fatalf("%s old key: %s", p.ID, msg)
		}
	}
}

func TestWildcardTrustLetsAnotherRepositoryIn(t *testing.T) {
	for _, p := range pipelines {
		v := walk(t, "c", p.ID, 90, true)
		if v.Retired || !strings.Contains(strings.Join(v.Blockers, " "), "Another team's repository gets in") {
			t.Fatalf("%s: %v", p.ID, v.Blockers)
		}
	}
}

func TestNothingIsDeletedWithoutProof(t *testing.T) {
	do(t, "d", request{Pipeline: "commission", Action: "plan", Window: 90})
	if do(t, "d", request{Pipeline: "commission", Action: "retire"}).Retired {
		t.Fatal("deleted before replay and attacks")
	}
}

func TestExchangeRefusesForeignKeyAndAudience(t *testing.T) {
	other, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		t.Fatal(err)
	}
	now := time.Now()
	tr := trustFor(&pipelines[0], false)
	c := Claims{Iss: issuer, Aud: tr.Aud, Sub: tr.Sub, Exp: now.Add(time.Minute).Unix()}
	if _, err := exchange(&shared.key.PublicKey, tr, sign(shared.key, c), now); err != nil {
		t.Fatal(err)
	}
	if _, err := exchange(&shared.key.PublicKey, tr, sign(other, c), now); err == nil {
		t.Fatal("foreign signature accepted")
	}
	c.Aud = "elsewhere"
	if _, err := exchange(&shared.key.PublicKey, tr, sign(shared.key, c), now); err == nil {
		t.Fatal("wrong audience accepted")
	}
}

func TestMatch(t *testing.T) {
	for _, c := range []struct {
		p, s string
		want bool
	}{{"a/*", "a/b", true}, {"a/*", "b/a", false}, {"a", "ab", false}, {"a*c", "abc", true}, {"a*c", "abd", false}} {
		if match(c.p, c.s) != c.want {
			t.Fatalf("%q %q", c.p, c.s)
		}
	}
}

func TestOutputNamesNoStandingKey(t *testing.T) {
	for i := range pipelines {
		p := &pipelines[i]
		out := workflow(p) + terraform(p, trustFor(p, false), leastPrivilege(p, 90))
		if strings.Contains(out, p.Key.Name) || strings.Contains(out, "aws_iam_access_key") || strings.Contains(out, "service_account_key") {
			t.Fatalf("%s still uses a stored key", p.ID)
		}
	}
}

// The page reads blockers.length, so an empty list must not encode as null.
func TestNoBlockersEncodeAsList(t *testing.T) {
	v := do(t, "e", request{Pipeline: "commission", Action: "plan", Window: 90})
	do(t, "e", request{Pipeline: v.ID, Action: "replay"})
	v = do(t, "e", request{Pipeline: v.ID, Action: "attack"})
	if v.Blockers == nil || len(v.Blockers) != 0 {
		t.Fatalf("blockers=%#v", v.Blockers)
	}
}

func TestHTTP(t *testing.T) {
	h := shared.handler()
	for body, want := range map[string]int{`{"action":""}`: 200, `{"pipeline":"nope","action":"plan"}`: 400, `x`: 400} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(http.MethodPost, "/api/act", strings.NewReader(body)))
		if w.Code != want {
			t.Fatalf("%s: %d", body, w.Code)
		}
	}
}
