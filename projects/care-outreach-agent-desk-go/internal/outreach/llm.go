package outreach

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"os"
	"strconv"
	"strings"
	"time"
)

type Reply struct {
	Text  string
	Tier  string
	Label string
}

var ErrLimit = errors.New("model rate limit reached")

// Drafter is the provider seam: the gateway client below fronts Anthropic, OpenAI or Bedrock models;
// tests and offline mode use nil, which selects the deterministic wording.
type Drafter interface {
	Draft(ctx context.Context, system, prompt, visitor string, maxTokens int) (*Reply, error)
}

type Gateway struct {
	Base    string
	Timeout time.Duration
	Client  *http.Client
}

func GatewayFromEnv() *Gateway {
	base := strings.TrimRight(os.Getenv("LLM_GATEWAY_URL"), "/")
	if base == "" {
		return nil
	}
	secs, err := strconv.Atoi(os.Getenv("LLM_TIMEOUT"))
	if err != nil || secs <= 0 {
		secs = 15
	}
	return &Gateway{Base: base, Timeout: time.Duration(secs) * time.Second, Client: http.DefaultClient}
}

func (g *Gateway) Draft(ctx context.Context, system, prompt, visitor string, maxTokens int) (*Reply, error) {
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}},
		"max_tokens": maxTokens,
	})
	ctx, cancel := context.WithTimeout(ctx, g.Timeout)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "POST", g.Base+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return nil, nil
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := g.Client.Do(req)
	if err != nil {
		return nil, nil
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(resp.Body)
	if resp.StatusCode == http.StatusTooManyRequests {
		return nil, ErrLimit
	}
	if resp.StatusCode != http.StatusOK {
		return nil, nil
	}
	var d struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if json.Unmarshal(raw, &d) != nil || len(d.Choices) == 0 || d.Tier == "offline" {
		return nil, nil
	}
	tier := d.Tier
	if tier == "" {
		tier = "?"
	}
	return &Reply{strings.TrimSpace(d.Choices[0].Message.Content), tier, d.Label}, nil
}

func SourceLabel(r *Reply, usedFallback bool) string {
	switch {
	case usedFallback:
		return "offline rules (model output rejected by validator)"
	case r == nil:
		return "offline rules (no model answered)"
	case r.Tier == "fallback" || r.Tier == "offline":
		if r.Label != "" {
			return r.Label
		}
		return "small fallback model"
	case r.Label != "":
		return r.Label
	}
	return "free hosted model"
}
