// Package llm calls the shared OpenAI-compatible gateway. Callers always have a path that works without it.
package llm

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"strings"
	"time"
)

type Reply struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
	Model string `json:"model"`
}

type Chat func(ctx context.Context, visitor, system, user string, maxTokens int) (Reply, error)

var retryWait = 10 * time.Second

var ErrOff = errors.New("no model gateway is configured")

func Gateway() Chat {
	base := strings.TrimRight(os.Getenv("LLM_GATEWAY_URL"), "/")
	client := &http.Client{}
	return func(ctx context.Context, visitor, system, user string, maxTokens int) (Reply, error) {
		if base == "" {
			return Reply{}, ErrOff
		}
		body, _ := json.Marshal(map[string]any{"max_tokens": maxTokens, "temperature": 0, "messages": []map[string]string{
			{"role": "system", "content": system}, {"role": "user", "content": user}}})
		// The gateway answers 429 when its queue is full and asks callers to come back.
		ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
		defer cancel()
		var res *http.Response
		for {
			req, err := http.NewRequestWithContext(ctx, http.MethodPost, base+"/v1/chat/completions", bytes.NewReader(body))
			if err != nil {
				return Reply{}, err
			}
			req.Header.Set("content-type", "application/json")
			req.Header.Set("x-visitor-id", visitor)
			if res, err = client.Do(req); err != nil {
				if ctx.Err() == nil {
					return Reply{}, errors.New("the model gateway could not be reached")
				}
				return Reply{}, errors.New("the shared free model did not answer in time (it is busy); try again in a minute")
			}
			if res.StatusCode != http.StatusTooManyRequests || res.Header.Get("Retry-After") != "10" {
				break
			}
			res.Body.Close()
			select {
			case <-ctx.Done():
				return Reply{}, errors.New("the shared free model stayed busy; try again in a minute")
			case <-time.After(retryWait):
			}
		}
		defer res.Body.Close()
		if res.StatusCode != http.StatusOK {
			return Reply{}, fmt.Errorf("the model gateway is busy (HTTP %d); try again shortly", res.StatusCode)
		}
		var d struct {
			Model   string `json:"model"`
			Tier    string `json:"x_tier"`
			Label   string `json:"x_label"`
			Choices []struct {
				Message struct{ Content string } `json:"message"`
			} `json:"choices"`
		}
		if err := json.NewDecoder(res.Body).Decode(&d); err != nil || len(d.Choices) == 0 {
			return Reply{}, errors.New("the model gateway sent an unreadable reply")
		}
		if d.Tier == "offline" {
			return Reply{}, errors.New("no model is available right now (offline tier)")
		}
		return Reply{d.Choices[0].Message.Content, d.Tier, d.Label, d.Model}, nil
	}
}
