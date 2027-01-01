package devices

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"

	"cutoffcheck/internal/netmodel"
)

type Client struct {
	Base, Space, Session string
}

var web = &http.Client{Timeout: 10 * time.Second}

func (c Client) call(ctx context.Context, method, path string, body []byte, out any) error {
	req, err := http.NewRequestWithContext(ctx, method, c.Base+"/v1/"+url.PathEscape(c.Space)+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	if c.Session != "" {
		req.Header.Set(SessionHeader, c.Session)
	}
	res, err := web.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(res.Body, 1<<20))
	if err != nil {
		return err
	}
	if res.StatusCode == http.StatusNotFound {
		return ErrNotFound
	}
	if res.StatusCode >= 300 {
		var e struct{ Error string }
		_ = json.Unmarshal(raw, &e)
		for _, known := range []error{ErrChanged, ErrBusy, ErrLocked, ErrBroken} {
			if e.Error == known.Error() {
				return known
			}
		}
		return fmt.Errorf("device service: %d %s", res.StatusCode, e.Error)
	}
	if out == nil {
		return nil
	}
	return json.Unmarshal(raw, out)
}

func object(kind, device, name string) string {
	return "/" + url.PathEscape(kind) + "/" + url.PathEscape(device) + "/" + url.PathEscape(name)
}

func (c Client) List(ctx context.Context) (Listing, error) {
	var l Listing
	err := c.call(ctx, http.MethodGet, "", nil, &l)
	return l, err
}

func (c Client) Get(ctx context.Context, kind, device, name string) (netmodel.Object, error) {
	var o netmodel.Object
	err := c.call(ctx, http.MethodGet, object(kind, device, name), nil, &o)
	return o, err
}

func (c Client) Put(ctx context.Context, o netmodel.Object) error {
	return c.call(ctx, http.MethodPut, object(o.Kind, o.Device, o.Name), o.Body, nil)
}

func (c Client) Delete(ctx context.Context, kind, device, name string) error {
	return c.call(ctx, http.MethodDelete, object(kind, device, name), nil, nil)
}

// Open asks for the devices, as they were at revision, and returns a client that may write.
func (c Client) Open(ctx context.Context, revision int) (Client, error) {
	var out struct{ Token string }
	body, _ := json.Marshal(map[string]int{"revision": revision})
	if err := c.call(ctx, http.MethodPost, "/session", body, &out); err != nil {
		return c, err
	}
	c.Session = out.Token
	return c, nil
}

func (c Client) Close(ctx context.Context) error {
	return c.call(ctx, http.MethodDelete, "/session", nil, nil)
}
