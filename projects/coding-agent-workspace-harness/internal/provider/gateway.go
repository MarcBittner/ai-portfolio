package provider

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

	"harness/internal/tools"
)

var errUnknownScenario = errors.New("unknown scenario")

// Gateway talks to any OpenAI-compatible chat endpoint (the shared LLM gateway) and parses one JSON tool call.
type Gateway struct {
	URL    string
	Client *http.Client
}

func NewGateway(url string) *Gateway {
	return &Gateway{URL: strings.TrimRight(url, "/"), Client: &http.Client{Timeout: 120 * time.Second}}
}

func (g *Gateway) Name() string { return "gateway" }

func catalogue() string {
	var b strings.Builder
	for _, t := range tools.All() {
		fmt.Fprintf(&b, "- %s", t.Name)
		var ps []string
		for k := range t.Params {
			ps = append(ps, k)
		}
		if len(ps) > 0 {
			fmt.Fprintf(&b, "(%s)", strings.Join(sorted(ps), ", "))
		}
		fmt.Fprintf(&b, ": %s\n", t.Description)
	}
	return b.String()
}

func sorted(s []string) []string {
	for i := range s {
		for j := i + 1; j < len(s); j++ {
			if s[j] < s[i] {
				s[i], s[j] = s[j], s[i]
			}
		}
	}
	return s
}

func (g *Gateway) Next(ctx context.Context, st State, visitor string) (Proposal, error) {
	system := st.Prompt + "\nTools:\n" + catalogue() + "Reply with exactly one JSON object and nothing else: {\"tool\":\"<name>\",\"args\":{...}}."
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": st.Window.Text + "\nNext tool call:"}},
		"max_tokens": 80,
	})
	req, _ := http.NewRequestWithContext(ctx, http.MethodPost, g.URL+"/v1/chat/completions", bytes.NewReader(body))
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := g.Client.Do(req)
	if err != nil {
		return Proposal{}, err
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if resp.StatusCode == http.StatusTooManyRequests {
		return Proposal{}, errors.New("gateway rate limit reached")
	}
	if resp.StatusCode != http.StatusOK {
		return Proposal{}, fmt.Errorf("gateway status %d", resp.StatusCode)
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
	if err := json.Unmarshal(raw, &out); err != nil || len(out.Choices) == 0 {
		return Proposal{}, errors.New("gateway reply not understood")
	}
	call, err := ParseCall(out.Choices[0].Message.Content)
	prop := Proposal{Call: call, Source: "model", Tier: out.Tier, Label: out.Label, DeclaresRisk: true}
	if err != nil {
		prop.Note = err.Error()
	}
	return prop, err
}

// ParseCall extracts the first JSON object from a model reply.
func ParseCall(text string) (tools.Call, error) {
	i, j := strings.Index(text, "{"), strings.LastIndex(text, "}")
	if i < 0 || j <= i {
		return tools.Call{}, errors.New("reply had no JSON object")
	}
	var c tools.Call
	if err := json.Unmarshal([]byte(text[i:j+1]), &c); err != nil {
		return tools.Call{}, errors.New("reply JSON did not parse")
	}
	if c.Args == nil {
		c.Args = map[string]any{}
	}
	if _, ok := tools.Get(c.Tool); !ok {
		return tools.Call{}, fmt.Errorf("unknown tool %q", c.Tool)
	}
	return c, nil
}
