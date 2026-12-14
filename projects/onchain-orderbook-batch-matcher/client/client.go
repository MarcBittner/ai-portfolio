// Package client is a small typed Go client for the order book's REST API.
package client

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"

	"orderbook/internal/engine"
)

type Client struct {
	Base string
	HTTP *http.Client
}

func New(base string) *Client {
	return &Client{Base: base, HTTP: &http.Client{Timeout: 10 * time.Second}}
}

type APIError struct {
	Status  int
	Message string
}

func (e *APIError) Error() string { return fmt.Sprintf("orderbook api: %d %s", e.Status, e.Message) }

func (c *Client) do(method, path string, body, out any) error {
	var rd io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			return err
		}
		rd = bytes.NewReader(b)
	}
	req, err := http.NewRequest(method, c.Base+path, rd)
	if err != nil {
		return err
	}
	req.Header.Set("content-type", "application/json")
	resp, err := c.HTTP.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, 8<<20))
	if resp.StatusCode >= 300 {
		var e struct {
			Error string `json:"error"`
		}
		_ = json.Unmarshal(raw, &e)
		return &APIError{resp.StatusCode, e.Error}
	}
	if out == nil {
		return nil
	}
	return json.Unmarshal(raw, out)
}

func (c *Client) Place(trader string, side engine.Side, price, qty int64) error {
	return c.do("POST", "/v1/orders", map[string]any{"trader": trader, "side": side, "price": price, "qty": qty}, nil)
}

func (c *Client) Cancel(trader string, id uint64) error {
	return c.do("DELETE", fmt.Sprintf("/v1/orders/%d?trader=%s", id, url.QueryEscape(trader)), nil, nil)
}

func (c *Client) Book() (engine.Book, error) {
	var out struct {
		Book engine.Book `json:"book"`
	}
	err := c.do("GET", "/v1/orderbook", nil, &out)
	return out.Book, err
}

func (c *Client) ProduceBlock() (engine.Block, error) {
	var out struct {
		Block engine.Block `json:"block"`
	}
	err := c.do("POST", "/v1/blocks", nil, &out)
	return out.Block, err
}

func (c *Client) Block(height uint64) (engine.Block, error) {
	var b engine.Block
	err := c.do("GET", fmt.Sprintf("/v1/blocks/%d", height), nil, &b)
	return b, err
}
