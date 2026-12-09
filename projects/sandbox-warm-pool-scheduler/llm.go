package main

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

type LLM struct {
	Base   string
	Client *http.Client
}

type gwReply struct {
	Choices []struct {
		Message struct {
			Content string `json:"content"`
		} `json:"message"`
	} `json:"choices"`
	Tier  string `json:"x_tier"`
	Label string `json:"x_label"`
}

type AINote struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
}

func (l *LLM) chat(system, prompt, visitor string, maxTokens int) (text, tier, label, fail string) {
	if l == nil || l.Base == "" {
		return "", "offline", "", "no gateway configured"
	}
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}},
		"max_tokens": maxTokens,
	})
	ctx, cancel := context.WithTimeout(context.Background(), 75*time.Second)
	defer cancel()
	req, _ := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(l.Base, "/")+"/v1/chat/completions", bytes.NewReader(body))
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	res, err := l.Client.Do(req)
	if err != nil {
		return "", "offline", "", "gateway unreachable"
	}
	defer res.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(res.Body, 1<<20))
	if res.StatusCode == 429 {
		return "", "offline", "", "rate limit reached"
	}
	if res.StatusCode != 200 {
		return "", "offline", "", fmt.Sprintf("gateway HTTP %d", res.StatusCode)
	}
	var g gwReply
	if json.Unmarshal(raw, &g) != nil || len(g.Choices) == 0 {
		return "", "offline", "", "gateway reply unreadable"
	}
	label = g.Label
	if (g.Tier == "fallback" || g.Tier == "offline") && label == "" {
		label = "answered by a small fallback model"
	}
	return strings.TrimSpace(g.Choices[0].Message.Content), g.Tier, label, ""
}

var numRe = regexp.MustCompile(`\d+`)

// numbersSubset is the checker: a model reply may not contain a number the scheduler did not produce.
func numbersSubset(text, facts string) bool {
	have := map[string]bool{}
	for _, n := range numRe.FindAllString(facts, -1) {
		have[n] = true
	}
	for _, n := range numRe.FindAllString(text, -1) {
		if !have[n] {
			return false
		}
	}
	return true
}

func (l *LLM) Explain(facts, visitor string) *AINote {
	fallback := "Rule-based summary: " + facts + "."
	system := "You are an on-call infrastructure engineer. Explain a sandbox scheduling decision to the developer of an AI agent in two short plain sentences. Use only the facts given and no numbers that are not in them."
	text, tier, label, fail := l.chat(system, "Facts: "+facts+".", visitor, 90)
	if fail != "" {
		return &AINote{Text: fallback, Tier: "offline", Label: "deterministic template (" + fail + ")"}
	}
	text = strings.ReplaceAll(strings.ReplaceAll(text, "**", ""), "\n", " ")
	if text == "" || len(text) > 600 || !numbersSubset(text, facts) {
		return &AINote{Text: fallback, Tier: "offline", Label: "deterministic template (model reply rejected by the checker)"}
	}
	return &AINote{Text: text, Tier: tier, Label: label}
}
