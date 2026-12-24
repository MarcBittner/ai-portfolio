// Package guard decides whether a target may be attacked, and makes sure no connection goes anywhere else.
package guard

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/netip"
	"net/url"
	"strings"
	"time"
)

const AllowPath = "/.well-known/cpa-allow"

// Refused says that the target may not be attacked. Token is what a public staging copy must serve.
type Refused struct {
	Reason string
	Token  string
}

func (r *Refused) Error() string { return r.Reason }

type Resolver interface {
	LookupNetIP(ctx context.Context, network, host string) ([]netip.Addr, error)
}

type Target struct {
	Base   string
	Client *http.Client
}

// Token is the text a target serves at AllowPath. It names the host, so a copy on another host does not count.
func Token(u *url.URL) string {
	sum := sha256.Sum256([]byte("consent-path-attacker may test " + strings.ToLower(u.Host)))
	return "cpa-allow-" + hex.EncodeToString(sum[:16])
}

func near(a netip.Addr) bool {
	a = a.Unmap()
	return a.IsLoopback() || a.IsPrivate()
}

// Check resolves the target and refuses it unless every address is loopback or private, or it opted in.
func Check(ctx context.Context, target string, res Resolver) (*Target, error) {
	u, err := url.Parse(target)
	if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Hostname() == "" {
		return nil, &Refused{Reason: fmt.Sprintf("%q is not an http address", target)}
	}
	if u.User != nil || u.RawQuery != "" || u.Fragment != "" {
		return nil, &Refused{Reason: "the target must be a plain address such as http://localhost:9000"}
	}
	if res == nil {
		res = net.DefaultResolver
	}
	addrs, err := lookup(ctx, res, u.Hostname())
	if err != nil {
		return nil, &Refused{Reason: err.Error()}
	}
	allow := near
	if far := farOnes(addrs); len(far) > 0 {
		pinned := map[netip.Addr]bool{}
		for _, a := range addrs {
			if !near(a) && !a.Unmap().IsGlobalUnicast() {
				return nil, &Refused{Reason: fmt.Sprintf("%s is at %s, which is never a target", u.Hostname(), a)}
			}
			pinned[a.Unmap()] = true
		}
		allow = func(a netip.Addr) bool { return pinned[a.Unmap()] }
		if err := optedIn(ctx, u, client(res, allow)); err != nil {
			return nil, &Refused{
				Reason: fmt.Sprintf("%s is at the public address %s and has not allowed this test (%v)", u.Hostname(), far[0], err),
				Token:  Token(u),
			}
		}
	}
	return &Target{Base: strings.TrimSuffix(u.String(), "/"), Client: client(res, allow)}, nil
}

func lookup(ctx context.Context, res Resolver, host string) ([]netip.Addr, error) {
	if a, err := netip.ParseAddr(host); err == nil {
		return []netip.Addr{a}, nil
	}
	addrs, err := res.LookupNetIP(ctx, "ip", host)
	if err != nil {
		return nil, err
	}
	if len(addrs) == 0 {
		return nil, fmt.Errorf("%s has no address", host)
	}
	return addrs, nil
}

func farOnes(addrs []netip.Addr) (far []netip.Addr) {
	for _, a := range addrs {
		if !near(a) {
			far = append(far, a)
		}
	}
	return far
}

func optedIn(ctx context.Context, u *url.URL, c *http.Client) error {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "GET", u.Scheme+"://"+u.Host+AllowPath, nil)
	if err != nil {
		return err
	}
	resp, err := c.Do(req)
	if err != nil {
		return errors.New("it could not be asked")
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(io.LimitReader(resp.Body, 1024))
	if resp.StatusCode != 200 || strings.TrimSpace(string(body)) != Token(u) {
		return errors.New("the token is not served at " + AllowPath)
	}
	return nil
}

// client checks the address of every new connection, because a name can change its address between two calls.
func client(res Resolver, allow func(netip.Addr) bool) *http.Client {
	d := &net.Dialer{Timeout: 5 * time.Second}
	return &http.Client{
		Timeout: 15 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error {
			return http.ErrUseLastResponse
		},
		Transport: &http.Transport{
			MaxIdleConnsPerHost: 64,
			DialContext: func(ctx context.Context, network, address string) (net.Conn, error) {
				host, port, err := net.SplitHostPort(address)
				if err != nil {
					return nil, err
				}
				addrs, err := lookup(ctx, res, host)
				if err != nil {
					return nil, err
				}
				for _, a := range addrs {
					if !allow(a) {
						return nil, &Refused{Reason: fmt.Sprintf("%s now points to %s, which is not allowed", host, a)}
					}
				}
				var conn net.Conn
				for _, a := range addrs {
					if conn, err = d.DialContext(ctx, network, net.JoinHostPort(a.String(), port)); err == nil {
						return conn, nil
					}
				}
				return nil, err
			},
		},
	}
}
