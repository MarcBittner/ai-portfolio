// Package llm asks the shared gateway for wording and rejects text whose numbers, citations or node names code did not produce.
package llm

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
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
var citeRe = regexp.MustCompile(`\[(E\d+)\]`)
var bareCiteRe = regexp.MustCompile(`\bE\d+\b`)

// checkCites rejects a citation of an event that is not in the facts.
func checkCites(reply, facts string) error {
	for _, m := range citeRe.FindAllStringSubmatch(reply, -1) {
		if !strings.Contains(facts, "["+m[1]+"]") {
			return fmt.Errorf("reply cites [%s], which is not in the facts", m[1])
		}
	}
	return nil
}

var nodeRe = regexp.MustCompile(`\b[a-z]{2}-[a-z]+-[a-z0-9]\b`)

// Validate rejects a reply that names a node or states a number absent from the facts it was given.
func Validate(reply, facts string) error {
	if err := checkCites(reply, facts); err != nil {
		return err
	}
	for _, n := range nodeRe.FindAllString(strings.ToLower(reply), -1) {
		if !strings.Contains(facts, n) {
			return fmt.Errorf("reply names node %s, which is not in the facts", n)
		}
	}
	if bareCiteRe.MatchString(citeRe.ReplaceAllString(reply, "")) {
		return errors.New("reply uses an event id as if it were a thing")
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
func (c *Client) Ask(ctx context.Context, system, prompt, facts, fallback, visitor string, maxTokens int) Answer {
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
			var ne net.Error
			if ctx.Err() != nil || (errors.As(err, &ne) && ne.Timeout()) {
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
	if d.Tier == "offline" {
		return template(fallback, "gateway had no model to run; its offline reply only echoes the prompt")
	}
	text := strings.TrimSpace(d.Choices[0].Message.Content)
	if text == "" {
		return template(fallback, "empty model reply")
	}
	if err := Validate(text, facts); err != nil {
		return template(fallback, "model reply rejected: "+err.Error())
	}
	label := d.Label
	if label == "" {
		label = d.Tier
	}
	return Answer{Text: text, Source: "model", Tier: d.Tier, Label: label}
}
