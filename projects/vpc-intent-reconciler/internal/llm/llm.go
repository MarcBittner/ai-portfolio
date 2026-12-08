package llm

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"
)

type Client struct {
	URL  string
	HTTP *http.Client
}

type Answer struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
}

var ErrBusy = errors.New("the model queue is full, try again in a few seconds")

func New(url string) *Client {
	return &Client{strings.TrimRight(url, "/"), &http.Client{Timeout: 90 * time.Second}}
}

func (c *Client) Enabled() bool { return c != nil && c.URL != "" }

func (c *Client) Chat(ctx context.Context, system, prompt, visitor string, maxTokens int) (Answer, error) {
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}},
		"max_tokens": maxTokens,
	})
	req, err := http.NewRequestWithContext(ctx, "POST", c.URL+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return Answer{}, err
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := c.HTTP.Do(req)
	if err != nil {
		return Answer{}, err
	}
	defer resp.Body.Close()
	if resp.StatusCode == 429 {
		return Answer{}, ErrBusy
	}
	if resp.StatusCode != 200 {
		return Answer{}, fmt.Errorf("gateway returned %d", resp.StatusCode)
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&d); err != nil || len(d.Choices) == 0 {
		return Answer{}, fmt.Errorf("unreadable gateway reply")
	}
	return Answer{strings.TrimSpace(d.Choices[0].Message.Content), d.Tier, d.Label}, nil
}
