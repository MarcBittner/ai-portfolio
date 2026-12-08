// Package llm asks the shared gateway for wording and rejects text whose numbers or cited ids code did not compute.
package llm

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"
)

type Client struct {
	URL     string
	HTTP    *http.Client
	MaxWait time.Duration
}

func New(url string) *Client {
	if url == "" {
		return nil
	}
	return &Client{URL: strings.TrimRight(url, "/"), HTTP: &http.Client{Timeout: 90 * time.Second}, MaxWait: 12 * time.Second}
}

type Answer struct {
	Text   string `json:"text"`
	Source string `json:"source"`
	Tier   string `json:"tier"`
	Label  string `json:"label"`
}

var numRe = regexp.MustCompile(`\d+(?:\.\d+)?`)

var citeRe = regexp.MustCompile(`\[([A-Z]+-?\d+)\]`)

// Validate rejects a reply that states a number absent from the facts, cites an id the code did not produce, or cites nothing.
func Validate(reply, facts string, cites []string) error {
	allowed := map[string]bool{}
	for _, c := range cites {
		allowed[c] = true
	}
	found := citeRe.FindAllStringSubmatch(reply, -1)
	if len(cites) > 0 && len(found) == 0 {
		return fmt.Errorf("reply cites no evidence id")
	}
	for _, m := range found {
		if !allowed[m[1]] {
			return fmt.Errorf("reply cites %s, which the code did not produce", m[1])
		}
	}
	have := map[string]bool{}
	for _, n := range numRe.FindAllString(facts, -1) {
		have[n] = true
	}
	for _, n := range numRe.FindAllString(reply, -1) {
		if !have[n] {
			return fmt.Errorf("reply states %s, which is not in the facts", n)
		}
	}
	return nil
}

func template(fallback, why string) Answer {
	return Answer{Text: fallback, Source: "template", Tier: "offline", Label: "deterministic template (" + why + ")"}
}

// Ask returns model text when the gateway answers and the text passes Validate; otherwise the template, labelled.
func (c *Client) Ask(ctx context.Context, system, prompt, facts string, cites []string, fallback, visitor string, maxTokens int) Answer {
	if c == nil {
		return template(fallback, "no gateway configured")
	}
	body, _ := json.Marshal(map[string]any{"messages": []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}}, "max_tokens": maxTokens})
	var raw []byte
	for attempt := 0; ; attempt++ {
		req, _ := http.NewRequestWithContext(ctx, http.MethodPost, c.URL+"/v1/chat/completions", bytes.NewReader(body))
		req.Header.Set("content-type", "application/json")
		req.Header.Set("x-visitor-id", visitor)
		resp, err := c.HTTP.Do(req)
		if err != nil {
			if ctx.Err() != nil {
				return template(fallback, "shared model is busy, timed out")
			}
			return template(fallback, "gateway unreachable")
		}
		raw, _ = io.ReadAll(io.LimitReader(resp.Body, 1<<20))
		resp.Body.Close()
		if resp.StatusCode == http.StatusOK {
			break
		}
		if resp.StatusCode != http.StatusTooManyRequests {
			return template(fallback, fmt.Sprintf("gateway status %d", resp.StatusCode))
		}
		var e struct {
			Error struct {
				Limit      string `json:"limit"`
				RetryAfter int    `json:"retry_after"`
			} `json:"error"`
		}
		_ = json.Unmarshal(raw, &e)
		if e.Error.Limit != "busy" {
			return template(fallback, "model allowance reached, try later")
		}
		if attempt >= 2 {
			return template(fallback, "shared model is busy")
		}
		wait := time.Duration(e.Error.RetryAfter) * time.Second
		if wait <= 0 || wait > c.MaxWait {
			wait = c.MaxWait
		}
		select {
		case <-time.After(wait):
		case <-ctx.Done():
			return template(fallback, "shared model is busy")
		}
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if json.Unmarshal(raw, &d) != nil || len(d.Choices) == 0 {
		return template(fallback, "gateway reply not understood")
	}
	text := strings.TrimSpace(d.Choices[0].Message.Content)
	if text == "" {
		return template(fallback, "empty model reply")
	}
	if err := Validate(text, facts, cites); err != nil {
		return template(fallback, "model reply rejected: "+err.Error())
	}
	label := d.Label
	if label == "" {
		label = d.Tier
	}
	return Answer{Text: text, Source: "model", Tier: d.Tier, Label: label}
}
