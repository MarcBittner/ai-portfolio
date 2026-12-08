// Package llm asks the shared gateway for a change set; code parses it and rejects numbers it did not measure.
package llm

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"
)

type Client struct {
	URL       string
	HTTP      *http.Client
	RetryWait time.Duration
}

const busyAttempts = 5

func New(url string, timeout time.Duration) *Client {
	if url == "" {
		return nil
	}
	return &Client{URL: strings.TrimRight(url, "/"), HTTP: &http.Client{Timeout: timeout}, RetryWait: 10 * time.Second}
}

type Proposal struct {
	Changes map[string]any `json:"changes"`
	Reason  string         `json:"reason"`
	Tier    string         `json:"tier"`
	Label   string         `json:"label"`
	Raw     string         `json:"raw,omitempty"`
}

func (c *Client) Propose(ctx context.Context, system, prompt, visitor string) (Proposal, error) {
	var p Proposal
	if c == nil {
		return p, errors.New("no gateway configured")
	}
	body, _ := json.Marshal(map[string]any{"messages": []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}}, "max_tokens": 160, "temperature": 0})
	var resp *http.Response
	for attempt := 1; ; attempt++ {
		req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.URL+"/v1/chat/completions", bytes.NewReader(body))
		if err != nil {
			return p, err
		}
		req.Header.Set("content-type", "application/json")
		req.Header.Set("x-visitor-id", visitor)
		if resp, err = c.HTTP.Do(req); err != nil {
			return p, errors.New("gateway unreachable or timed out")
		}
		if resp.StatusCode != http.StatusTooManyRequests {
			break
		}
		var e struct {
			Error struct {
				Limit string `json:"limit"`
			} `json:"error"`
		}
		_ = json.NewDecoder(io.LimitReader(resp.Body, 4096)).Decode(&e)
		resp.Body.Close()
		if e.Error.Limit != "busy" {
			return p, errors.New("model allowance reached, try later")
		}
		if attempt == busyAttempts {
			return p, errors.New("shared model is busy")
		}
		select {
		case <-time.After(c.RetryWait):
		case <-ctx.Done():
			return p, errors.New("shared model is busy")
		}
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return p, fmt.Errorf("gateway status %d", resp.StatusCode)
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&d) != nil || len(d.Choices) == 0 {
		return p, errors.New("gateway reply not understood")
	}
	if d.Tier == "offline" {
		return p, errors.New("gateway had no model to run")
	}
	p, err := Parse(d.Choices[0].Message.Content, prompt)
	p.Tier, p.Label = d.Tier, d.Label
	if p.Label == "" {
		p.Label = d.Tier
	}
	return p, err
}

var numRe = regexp.MustCompile(`\d+(?:\.\d+)?`)

// Parse takes the first JSON object in the reply. A reason stating a number absent from facts is withheld.
func Parse(reply, facts string) (Proposal, error) {
	p := Proposal{Raw: strings.TrimSpace(reply)}
	i := strings.Index(reply, "{")
	if i < 0 {
		return p, errors.New("model reply held no JSON object")
	}
	var v struct {
		Changes map[string]any `json:"changes"`
		Reason  string         `json:"reason"`
	}
	if err := json.NewDecoder(strings.NewReader(reply[i:])).Decode(&v); err != nil || len(v.Changes) == 0 {
		return p, errors.New("model reply was not a usable change set")
	}
	have := map[string]bool{}
	for _, n := range numRe.FindAllString(facts, -1) {
		have[n] = true
	}
	p.Changes, p.Reason = v.Changes, v.Reason
	for _, n := range numRe.FindAllString(v.Reason, -1) {
		if !have[n] {
			p.Reason = "reason withheld: it stated " + n + ", which the load test did not measure"
			break
		}
	}
	return p, nil
}
