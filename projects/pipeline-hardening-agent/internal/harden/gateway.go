package harden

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

// Gateway is any OpenAI-compatible chat endpoint.
type Gateway struct {
	URL    string
	Client *http.Client
}

func NewGateway(url string) *Gateway {
	return &Gateway{URL: strings.TrimRight(url, "/"), Client: &http.Client{Timeout: 45 * time.Second}}
}

func (g *Gateway) Complete(ctx context.Context, system, user, visitor string, maxTokens int) (string, string, string, error) {
	body, _ := json.Marshal(map[string]any{
		"messages":    []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}},
		"max_tokens":  maxTokens,
		"temperature": 0,
	})
	var resp *http.Response
	for attempt := 0; ; attempt++ {
		req, err := http.NewRequestWithContext(ctx, http.MethodPost, g.URL+"/v1/chat/completions", bytes.NewReader(body))
		if err != nil {
			return "", "", "", err
		}
		req.Header.Set("content-type", "application/json")
		req.Header.Set("x-visitor-id", visitor)
		if resp, err = g.Client.Do(req); err != nil {
			return "", "", "", errors.New("model gateway unreachable")
		}
		if resp.StatusCode != http.StatusTooManyRequests {
			break
		}
		resp.Body.Close()
		if attempt == 1 {
			return "", "", "", errors.New("model queue or quota limit reached")
		}
		select {
		case <-ctx.Done():
			return "", "", "", ctx.Err()
		case <-time.After(10 * time.Second):
		}
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", "", "", fmt.Errorf("model gateway status %d", resp.StatusCode)
	}
	var out struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&out); err != nil || len(out.Choices) == 0 {
		return "", "", "", errors.New("model reply not understood")
	}
	if out.Tier == "offline" {
		return "", out.Tier, out.Label, errors.New("no model available (gateway offline tier)")
	}
	return out.Choices[0].Message.Content, out.Tier, out.Label, nil
}
