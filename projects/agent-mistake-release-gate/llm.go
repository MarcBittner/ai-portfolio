package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strings"
	"time"
)

// Gateway is an OpenAI-compatible chat endpoint that picks the model itself and needs no key.
type Gateway struct {
	Base    string
	Timeout time.Duration
}

func (g Gateway) Ask(ctx context.Context, system, user, visitor string) (string, string, error) {
	ctx, cancel := context.WithTimeout(ctx, g.Timeout)
	defer cancel()
	body, err := json.Marshal(map[string]any{"temperature": 0, "max_tokens": 250, "messages": []map[string]string{
		{"role": "system", "content": system}, {"role": "user", "content": user}}})
	if err != nil {
		return "", "", err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, strings.TrimRight(g.Base, "/")+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return "", "", errors.New("The model address is not valid.")
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		if errors.Is(ctx.Err(), context.DeadlineExceeded) {
			return "", "", errors.New("The model did not answer in time.")
		}
		return "", "", errors.New("The model could not be reached.")
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return "", "", errors.New("The model service refused the request.")
	}
	var out struct {
		Model   string `json:"model"`
		Tier    string `json:"x_tier"`
		Label   string `json:"x_label"`
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(&out) != nil || len(out.Choices) == 0 || out.Tier == "offline" {
		return "", "", errors.New("No model is available right now.")
	}
	for _, label := range []string{out.Label, out.Model} {
		if label != "" {
			return out.Choices[0].Message.Content, "Language model: " + label, nil
		}
	}
	return out.Choices[0].Message.Content, "Language model", nil
}
