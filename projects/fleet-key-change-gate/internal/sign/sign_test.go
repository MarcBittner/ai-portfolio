package sign

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

var now = time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)

func lookup(id string) ([]byte, bool) {
	if id == "K1" {
		return []byte("0123456789abcdef0123456789abcdef"), true
	}
	return nil, false
}

func signed(id, secret string, at time.Time) *http.Request {
	r := httptest.NewRequest("POST", "/v1/batches", strings.NewReader(""))
	Request(r, id, []byte(secret), at, 7, []byte(`{"a":1}`))
	return r
}

func TestVerify(t *testing.T) {
	const good = "0123456789abcdef0123456789abcdef"
	body := []byte(`{"a":1}`)
	cases := []struct {
		name string
		req  func() *http.Request
		body []byte
		want string
	}{
		{"right key", func() *http.Request { return signed("K1", good, now) }, body, ""},
		{"wrong secret", func() *http.Request { return signed("K1", "ffff456789abcdef0123456789abcdef", now) }, body, BadSignature},
		{"deleted key", func() *http.Request { return signed("K0", good, now) }, body, UnknownKey},
		{"old time", func() *http.Request { return signed("K1", good, now.Add(-5*time.Minute-time.Second)) }, body, WrongTime},
		{"future time", func() *http.Request { return signed("K1", good, now.Add(5*time.Minute+time.Second)) }, body, WrongTime},
		{"inside the window", func() *http.Request { return signed("K1", good, now.Add(-4*time.Minute)) }, body, ""},
		{"changed body", func() *http.Request { return signed("K1", good, now) }, []byte(`{"a":2}`), BadSignature},
		{"changed batch number", func() *http.Request {
			r := signed("K1", good, now)
			r.Header.Set("X-Batch", "8")
			return r
		}, body, BadSignature},
		{"changed time header", func() *http.Request {
			r := signed("K1", good, now)
			o := signed("K1", good, now.Add(time.Second))
			r.Header.Set("X-Sent-At", o.Header.Get("X-Sent-At"))
			return r
		}, body, BadSignature},
		{"other path", func() *http.Request {
			r := signed("K1", good, now)
			r.URL.Path = "/v1/settings"
			return r
		}, body, BadSignature},
		{"no signature", func() *http.Request { return httptest.NewRequest("POST", "/v1/batches", nil) }, body, Malformed},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			got := Verify(c.req(), c.body, now, lookup)
			if got.Reason != c.want {
				t.Fatalf("got %q, want %q", got.Reason, c.want)
			}
			if c.want == "" && (got.KeyID != "K1" || got.Batch != 7) {
				t.Fatalf("got %+v", got)
			}
		})
	}
}
