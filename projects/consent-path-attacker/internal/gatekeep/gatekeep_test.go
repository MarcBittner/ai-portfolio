package gatekeep_test

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strconv"
	"sync"
	"testing"
	"time"

	"github.com/jackc/pgx/v5"

	"consentpath/internal/gatekeep"
	"consentpath/internal/testkit"
)

func TestMain(m *testing.M) { testkit.Main(m) }

type client struct {
	t    *testing.T
	base string
}

func start(t *testing.T, flags gatekeep.Flags) client {
	t.Helper()
	ctx := context.Background()
	schema := fmt.Sprintf("test_gk_%d", time.Now().UnixNano())
	svc, err := gatekeep.Start(ctx, testkit.DatabaseURL, schema, flags)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(svc.Handler())
	t.Cleanup(func() {
		srv.Close()
		svc.Close()
		if c, err := pgx.Connect(ctx, testkit.DatabaseURL); err == nil {
			_, _ = c.Exec(ctx, "DROP SCHEMA "+schema+" CASCADE")
			c.Close(ctx)
		}
	})
	return client{t, srv.URL}
}

type answer struct {
	status int
	etag   string
	body   map[string]any
}

func (a answer) get(k string) string { return fmt.Sprint(a.body[k]) }

func (c client) call(method, path string, headers map[string]string, body any) answer {
	raw, _ := json.Marshal(body)
	req, _ := http.NewRequest(method, c.base+path, bytes.NewReader(raw))
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		c.t.Error(err)
		return answer{}
	}
	defer resp.Body.Close()
	a := answer{status: resp.StatusCode, etag: resp.Header.Get("ETag")}
	_ = json.NewDecoder(resp.Body).Decode(&a.body)
	return a
}

var gameA, gameB = map[string]string{"X-Api-Key": "test-key-game-a"}, map[string]string{"X-Api-Key": "test-key-game-b"}

type m = map[string]any

func (c client) want(status int, a answer) answer {
	c.t.Helper()
	if a.status != status {
		c.t.Errorf("answered %d %v, want %d", a.status, a.body, status)
	}
	return a
}

func (c client) child(ask string) answer {
	return c.want(201, c.call("POST", "/v1/sessions", gameA, m{"birth_date": "2017-05-04", "country": "US", "ask_for": ask}))
}

func (c client) code(consent string) string {
	return c.call("GET", "/staging/inbox/"+consent, map[string]string{"X-Inbox-Key": gatekeep.InboxKey}, nil).get("code")
}

func (c client) chat(session string) bool {
	a := c.want(200, c.call("GET", "/v1/sessions/"+session, gameA, nil))
	return a.body["features"].(m)["open_chat"].(m)["enabled"].(bool)
}

func bearer(token string) map[string]string {
	return map[string]string{"Authorization": "Bearer " + token}
}

func TestReleaseWithoutHolesRefusesEachOfThem(t *testing.T) {
	c := start(t, gatekeep.Flags{})
	a, b := c.child("open_chat"), c.child("")
	consent, session := a.get("consent_id"), a.get("session_id")
	decision := "/v1/consents/" + consent + "/decision"

	c.want(403, c.call("POST", decision, bearer(a.get("page_token")), m{"decision": "approve"}))
	c.want(401, c.call("POST", decision, nil, m{"decision": "approve"}))
	c.want(403, c.call("POST", decision, nil, m{"decision": "approve", "code": "wrong"}))
	if c.chat(session) {
		t.Fatal("chat is on without a yes")
	}
	code := c.code(consent)
	yes := c.want(200, c.call("POST", decision, nil, m{"decision": "approve", "code": code}))
	c.want(409, c.call("POST", decision, nil, m{"decision": "approve", "code": code}))
	if !c.chat(session) {
		t.Fatal("chat is off after a yes")
	}
	c.want(403, c.call("POST", "/v1/sessions/"+b.get("session_id")+"/features", gameA, m{"feature": "open_chat", "consent_id": consent}))
	c.want(404, c.call("GET", "/v1/sessions/"+session, gameB, nil))
	c.want(404, c.call("DELETE", "/v1/consents/"+consent, gameB, nil))

	tag := c.call("GET", "/v1/sessions/"+session, gameA, nil).etag
	conditional := map[string]string{"X-Api-Key": "test-key-game-a", "If-None-Match": tag}
	c.want(304, c.call("GET", "/v1/sessions/"+session, conditional, nil))
	c.want(200, c.call("DELETE", "/v1/consents/"+consent, bearer(yes.get("page_token")), nil))
	c.want(200, c.call("GET", "/v1/sessions/"+session, conditional, nil))
	c.want(409, c.call("POST", decision, bearer(yes.get("page_token")), m{"decision": "approve"}))
	if c.chat(session) {
		t.Fatal("chat is on after the withdrawal")
	}
	if got := c.call("POST", "/v1/sessions/"+session+"/age-check", bearer(a.get("page_token")), m{"result": "passed"}).get("age_check"); got != "waiting" {
		t.Errorf("the browser's word was taken: %s", got)
	}
}

func (c client) webhook(session, secret string, at time.Time) (int, func() int) {
	raw, _ := json.Marshal(m{"session_id": session, "result": "passed"})
	stamp := strconv.FormatInt(at.UnixMilli(), 10)
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(stamp + "." + string(raw)))
	send := func() int {
		return c.call("POST", "/v1/webhooks/age-check", map[string]string{"X-Signed-At": stamp, "X-Signature": hex.EncodeToString(mac.Sum(nil))}, json.RawMessage(raw)).status
	}
	return send(), send
}

func TestSignedMessages(t *testing.T) {
	c := start(t, gatekeep.Flags{})
	a := c.child("")
	id := a.get("session_id")
	for name, x := range map[string]struct {
		secret string
		at     time.Time
		want   int
	}{
		"wrong secret":  {"other", time.Now(), 401},
		"ten hours old": {"test-signing-game-a", time.Now().Add(-10 * time.Hour), 409},
		"from tomorrow": {"test-signing-game-a", time.Now().Add(24 * time.Hour), 409},
	} {
		if got, _ := c.webhook(id, x.secret, x.at); got != x.want {
			t.Errorf("%s: %d", name, got)
		}
	}
	fresh := c.want(200, c.call("POST", "/v1/webhook-secret", gameA, nil)).get("webhook_secret")
	if got, _ := c.webhook(id, "test-signing-game-a", time.Now()); got != 204 {
		t.Errorf("the old secret must work for a while: %d", got)
	}
	got, again := c.webhook(id, fresh, time.Now())
	if got != 204 || again() != 204 {
		t.Error("a partner's retry must be answered with success")
	}
	c.want(204, c.call("DELETE", "/v1/sessions/"+id, gameA, nil))
	if again() == 204 {
		t.Error("an old message was taken after the deletion")
	}
	c.want(410, c.call("GET", "/v1/sessions/"+id, gameA, nil))
}

// All kinds of calls at once must not end in a deadlock or a server error.
func TestManyCallsOnOneSessionAtOnce(t *testing.T) {
	c := start(t, gatekeep.Flags{})
	for range 25 {
		a := c.child("open_chat")
		s, k := "/v1/sessions/"+a.get("session_id"), "/v1/consents/"+a.get("consent_id")
		code := c.code(a.get("consent_id"))
		var wg sync.WaitGroup
		for _, f := range []func() answer{
			func() answer { return c.call("POST", k+"/decision", nil, m{"decision": "approve", "code": code}) },
			func() answer { return c.call("POST", k+"/decision", nil, m{"decision": "refuse", "code": code}) },
			func() answer { return c.call("DELETE", k, gameA, nil) },
			func() answer { return c.call("POST", k+"/code", gameA, nil) },
			func() answer {
				return c.call("POST", s+"/features", gameA, m{"feature": "open_chat", "consent_id": a.get("consent_id")})
			},
			func() answer {
				return c.call("POST", "/v1/consents", gameA, m{"session_id": a.get("session_id"), "feature": "open_chat"})
			},
			func() answer { return c.call("DELETE", s, gameA, nil) },
		} {
			wg.Add(1)
			go func() {
				defer wg.Done()
				if a := f(); a.status >= 500 {
					t.Errorf("answered %d", a.status)
				}
			}()
		}
		wg.Wait()
	}
}
