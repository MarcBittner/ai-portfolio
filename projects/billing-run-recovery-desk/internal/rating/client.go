// Package rating asks the Ruby invoice service what each merchant owes, and keeps that service running.
package rating

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"sync"
	"time"

	"billingrecovery/internal/recovery"
)

const contractVersion = "v1"

type Client struct {
	URL  string
	HTTP *http.Client
	// Patience covers a cold start: the service needs a moment before it accepts a connection.
	Patience time.Duration

	mu    sync.Mutex
	saved []answer
}

type answer struct {
	request string
	rated   map[string]recovery.Rated
}

type wireInvoice struct {
	ID          string `json:"invoice_id"`
	Currency    string `json:"currency"`
	Plan        string `json:"plan"`
	Orders      int64  `json:"orders"`
	ServiceDays int64  `json:"service_days"`
	PeriodDays  int64  `json:"period_days"`
	Credit      int64  `json:"credit_minor"`
	TaxBps      int64  `json:"tax_bps"`
}

type wireAnswer struct {
	Version string `json:"version"`
	Results []struct {
		ID string `json:"invoice_id"`
		recovery.Rated
	} `json:"results"`
}

// Rate returns an amount or a reason for every invoice that names a plan. Anything less is an error:
// a partial answer must not look like a checked one.
func (c *Client) Rate(ctx context.Context, invoices []recovery.Invoice) (map[string]recovery.Rated, error) {
	rows := []wireInvoice{}
	for _, i := range invoices {
		if i.Plan != "" {
			rows = append(rows, wireInvoice{i.ID, i.Currency, i.Plan, i.Orders, i.ServiceDays, i.PeriodDays, i.Credit, i.TaxBps})
		}
	}
	if len(rows) == 0 {
		return nil, nil
	}
	body, err := json.Marshal(map[string]any{"invoices": rows})
	if err != nil {
		return nil, err
	}
	if rated, ok := c.lookup(string(body)); ok {
		return rated, nil
	}
	deadline := time.Now().Add(c.Patience)
	for {
		rated, err := c.ask(ctx, body, len(rows))
		if err == nil {
			for _, r := range rows {
				if _, ok := rated[r.ID]; !ok {
					return nil, fmt.Errorf("the invoice service left out %s", r.ID)
				}
			}
			c.save(string(body), rated)
			return rated, nil
		}
		if ctx.Err() != nil || time.Now().After(deadline) {
			return nil, err
		}
		time.Sleep(100 * time.Millisecond)
	}
}

func (c *Client) ask(ctx context.Context, body []byte, want int) (map[string]recovery.Rated, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.URL+"/v1/ratings", bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := c.HTTP.Do(req)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("the invoice service answered %d", res.StatusCode)
	}
	var a wireAnswer
	if err := json.NewDecoder(res.Body).Decode(&a); err != nil {
		return nil, err
	}
	if a.Version != contractVersion {
		return nil, fmt.Errorf("the invoice service speaks %q, this side reads %q", a.Version, contractVersion)
	}
	if len(a.Results) != want {
		return nil, errors.New("the invoice service did not answer for every invoice")
	}
	out := make(map[string]recovery.Rated, len(a.Results))
	for _, r := range a.Results {
		out[r.ID] = r.Rated
	}
	return out, nil
}

func (c *Client) lookup(request string) (map[string]recovery.Rated, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	for _, a := range c.saved {
		if a.request == request {
			return a.rated, true
		}
	}
	return nil, false
}

func (c *Client) save(request string, rated map[string]recovery.Rated) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if len(c.saved) >= 8 {
		c.saved = c.saved[1:]
	}
	c.saved = append(c.saved, answer{request, rated})
}
