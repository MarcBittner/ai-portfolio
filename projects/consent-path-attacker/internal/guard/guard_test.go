package guard

import (
	"context"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"net/netip"
	"net/url"
	"strings"
	"sync/atomic"
	"testing"
)

// names answers each lookup with the next list, and stays on the last one.
type names struct {
	lists [][]netip.Addr
	n     atomic.Int64
}

func (r *names) LookupNetIP(context.Context, string, string) ([]netip.Addr, error) {
	i := min(int(r.n.Add(1))-1, len(r.lists)-1)
	return r.lists[i], nil
}

func at(ips ...string) (out []netip.Addr) {
	for _, ip := range ips {
		out = append(out, netip.MustParseAddr(ip))
	}
	return out
}

func TestOnlyLoopbackAndPrivateAddressesAreTargets(t *testing.T) {
	ctx := context.Background()
	for target, ok := range map[string]bool{
		"http://127.0.0.1:9000": true, "http://10.1.2.3": true, "http://192.168.0.5:80": true, "http://[::1]:9000": true, "http://[fd00::1]": true,
		"http://192.0.2.10": false, "http://169.254.169.254": false, "http://0.0.0.0:80": false, "http://100.64.0.1": false,
		"http://[::ffff:169.254.169.254]": false, "ftp://127.0.0.1": false, "http://user@127.0.0.1": false, "127.0.0.1:9000": false, "": false,
	} {
		t.Run(target, func(t *testing.T) {
			t.Parallel()
			_, err := Check(ctx, target, nil)
			var no *Refused
			if (err == nil) != ok || (err != nil && !errors.As(err, &no)) {
				t.Errorf("%q: %v", target, err)
			}
		})
	}
	for _, mixed := range [][]netip.Addr{at("127.0.0.1", "192.0.2.10"), at("192.0.2.10"), at("10.0.0.1", "169.254.169.254")} {
		if _, err := Check(ctx, "http://staging.test", &names{lists: [][]netip.Addr{mixed}}); err == nil {
			t.Errorf("%v was accepted", mixed)
		}
	}
}

func TestANameThatMovesToAPublicAddressIsRefusedOnTheNextConnection(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { w.Header().Set("Connection", "close") }))
	defer srv.Close()
	u, _ := url.Parse(srv.URL)
	res := &names{lists: [][]netip.Addr{at("127.0.0.1"), at("127.0.0.1"), at("192.0.2.10")}}
	target, err := Check(context.Background(), "http://staging.test:"+u.Port(), res)
	if err != nil {
		t.Fatal(err)
	}
	resp, err := target.Client.Get(target.Base + "/")
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	_, err = target.Client.Get(target.Base + "/")
	var no *Refused
	if !errors.As(err, &no) || !strings.Contains(no.Reason, "192.0.2.10") {
		t.Errorf("the second connection: %v", err)
	}
}

func TestRedirectsAreNotFollowed(t *testing.T) {
	var reached atomic.Bool
	other := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { reached.Store(true) }))
	defer other.Close()
	srv := httptest.NewServer(http.RedirectHandler(other.URL, http.StatusFound))
	defer srv.Close()
	target, err := Check(context.Background(), srv.URL, nil)
	if err != nil {
		t.Fatal(err)
	}
	resp, err := target.Client.Get(target.Base)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != 302 || reached.Load() {
		t.Errorf("status %d, other host reached: %v", resp.StatusCode, reached.Load())
	}
}

func TestOptInNeedsTheExactTokenFromTheTargetItself(t *testing.T) {
	u, _ := url.Parse("http://staging.example:9000")
	serve := func(body string, status int) *http.Client {
		return &http.Client{Transport: roundTrip(func(r *http.Request) (*http.Response, error) {
			if r.URL.Path != AllowPath || r.URL.Host != u.Host {
				t.Errorf("asked %s", r.URL)
			}
			return &http.Response{StatusCode: status, Body: io.NopCloser(strings.NewReader(body)), Header: http.Header{}}, nil
		})}
	}
	if err := optedIn(context.Background(), u, serve(Token(u)+"\n", 200)); err != nil {
		t.Errorf("the right token: %v", err)
	}
	other, _ := url.Parse("http://other.example:9000")
	for body, status := range map[string]int{Token(other): 200, "": 200, "yes": 200, Token(u): 302} {
		if optedIn(context.Background(), u, serve(body, status)) == nil {
			t.Errorf("%q with %d was accepted", body, status)
		}
	}
}

type roundTrip func(*http.Request) (*http.Response, error)

func (f roundTrip) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func TestAnAllowedPublicTargetIsPinnedToItsAddresses(t *testing.T) {
	pinned := map[netip.Addr]bool{netip.MustParseAddr("192.0.2.10"): true}
	c := client(&names{lists: [][]netip.Addr{at("127.0.0.1")}}, func(a netip.Addr) bool { return pinned[a] })
	_, err := c.Transport.(*http.Transport).DialContext(context.Background(), "tcp", net.JoinHostPort("staging.example", "80"))
	var no *Refused
	if !errors.As(err, &no) {
		t.Errorf("a public target moved to loopback: %v", err)
	}
}
