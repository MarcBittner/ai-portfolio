package llm

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"
)

type Client struct {
	URL  string
	HTTP *http.Client
}

type Reply struct {
	Text  string
	Tier  string
	Label string
}

func New(url string) *Client {
	return &Client{URL: strings.TrimRight(url, "/"), HTTP: &http.Client{Timeout: 40 * time.Second}}
}

var ErrLimit = errors.New("visitor limit reached")

func (c *Client) Chat(ctx context.Context, system, prompt, visitor string, maxTokens int) (Reply, error) {
	if c == nil || c.URL == "" {
		return Reply{}, errors.New("no gateway configured")
	}
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}},
		"max_tokens": maxTokens,
	})
	req, _ := http.NewRequestWithContext(ctx, "POST", c.URL+"/v1/chat/completions", bytes.NewReader(body))
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := c.HTTP.Do(req)
	if err != nil {
		return Reply{}, err
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if resp.StatusCode == 429 {
		return Reply{}, ErrLimit
	}
	if resp.StatusCode != 200 {
		return Reply{}, fmt.Errorf("gateway status %d", resp.StatusCode)
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if err := json.Unmarshal(raw, &d); err != nil || len(d.Choices) == 0 {
		return Reply{}, errors.New("bad gateway reply")
	}
	return Reply{Text: strings.TrimSpace(d.Choices[0].Message.Content), Tier: d.Tier, Label: d.Label}, nil
}
