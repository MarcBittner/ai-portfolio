package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"os"
	"strings"
	"time"
)

const prompt = `You upgrade one Go file from httpkit v2 to v3. In v3 httpkit.RetryForever() is removed; use httpkit.Retry(n) with a small number such as 3. Client.Get now takes a context first: client.Get(ctx, url). Change nothing else. Reply with the complete file only, no explanation.`

func askModel(ctx context.Context, src string) (string, string, error) {
	url := strings.TrimRight(os.Getenv("LLM_GATEWAY_URL"), "/")
	if url == "" {
		return "", "", errors.New("no model is configured")
	}
	body, _ := json.Marshal(map[string]any{"max_tokens": 500, "temperature": 0, "messages": []map[string]string{
		{"role": "system", "content": prompt}, {"role": "user", "content": src}}})
	ctx, cancel := context.WithTimeout(ctx, 40*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, url+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return "", "", err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return "", "", errors.New("the model did not answer")
	}
	defer res.Body.Close()
	var out struct {
		Model   string `json:"model"`
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
	}
	if res.StatusCode != 200 || json.NewDecoder(res.Body).Decode(&out) != nil || len(out.Choices) == 0 {
		return "", "", errors.New("the model did not answer")
	}
	return unfence(out.Choices[0].Message.Content), out.Model, nil
}

func unfence(s string) string {
	if _, after, ok := strings.Cut(s, "```"); ok {
		after = strings.TrimPrefix(strings.TrimPrefix(after, "go"), "\n")
		code, _, _ := strings.Cut(after, "```")
		return code
	}
	return s
}
