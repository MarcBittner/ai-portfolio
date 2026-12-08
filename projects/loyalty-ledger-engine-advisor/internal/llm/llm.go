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

var ErrBusy = errors.New("model gateway is busy")

type Client struct {
	BaseURL string
	HTTP    *http.Client
}

func New(base string) *Client {
	if base == "" {
		return nil
	}
	return &Client{BaseURL: strings.TrimRight(base, "/"), HTTP: &http.Client{Timeout: 50 * time.Second}}
}

type Reply struct {
	Text  string
	Tier  string
	Label string
}

type Chatter interface {
	Chat(ctx context.Context, system, user, visitor string, maxTokens int) (Reply, error)
}

func (c *Client) Chat(ctx context.Context, system, user, visitor string, maxTokens int) (Reply, error) {
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}},
		"max_tokens": maxTokens,
	})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.BaseURL+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return Reply{}, err
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := c.HTTP.Do(req)
	if err != nil {
		return Reply{}, err
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if resp.StatusCode == http.StatusTooManyRequests {
		return Reply{}, ErrBusy
	}
	if resp.StatusCode != http.StatusOK {
		return Reply{}, fmt.Errorf("gateway returned %d", resp.StatusCode)
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if err := json.Unmarshal(raw, &d); err != nil || len(d.Choices) == 0 {
		return Reply{}, errors.New("gateway reply not understood")
	}
	return Reply{strings.TrimSpace(d.Choices[0].Message.Content), d.Tier, d.Label}, nil
}
