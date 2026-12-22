// Package client is the Go SDK for the sponsored placement API.
package client

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"

	"sponsoredmenu/ads"
)

type Client struct {
	Base string
	HTTP *http.Client
}

func New(base string) *Client {
	return &Client{Base: strings.TrimRight(base, "/"), HTTP: http.DefaultClient}
}

func (c *Client) post(ctx context.Context, path string, in, out any) error {
	body, err := json.Marshal(in)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.Base+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := c.HTTP.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return fmt.Errorf("%s: %s", path, res.Status)
	}
	return json.NewDecoder(res.Body).Decode(out)
}

func (c *Client) Decide(ctx context.Context, shopper, category string, slots int) (d ads.Decision, err error) {
	err = c.post(ctx, "/v1/decisions", map[string]any{"shopper_id": shopper, "category": category, "slots": slots}, &d)
	return d, err
}

func (c *Client) Event(ctx context.Context, token, kind string) (r ads.EventResult, err error) {
	err = c.post(ctx, "/v1/events", map[string]any{"token": token, "type": kind}, &r)
	return r, err
}

func (c *Client) Purchase(ctx context.Context, orderID, shopper, productID string) (r ads.EventResult, err error) {
	err = c.post(ctx, "/v1/purchases", map[string]any{"order_id": orderID, "shopper_id": shopper, "product_id": productID}, &r)
	return r, err
}
