package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"slices"
	"strings"
	"sync"
	"time"
)

type chatFunc func(ctx context.Context, prompt string) (text, model string, err error)

const system = `You read amendments to a trust. For each paragraph that changes the trust, return one operation.
Reply with JSON only: {"operations":[{"para":"id","kind":"set|remove|revoke|restate","value":"new value for set","target":"revoked document id for revoke","quote":"exact words copied from the paragraph"}]}.
"set" gives the new value of the section after this paragraph: an age in digits, a person's full name, or an amount like $1,000.
Leave out any paragraph you are not sure about.`

func gateway(base string) chatFunc {
	url := strings.TrimSuffix(strings.TrimRight(base, "/"), "/v1") + "/v1/chat/completions"
	return func(ctx context.Context, prompt string) (string, string, error) {
		body, _ := json.Marshal(map[string]any{"max_tokens": 600, "temperature": 0, "messages": []map[string]string{
			{"role": "system", "content": system}, {"role": "user", "content": prompt}}})
		req, err := http.NewRequestWithContext(ctx, "POST", url, bytes.NewReader(body))
		if err != nil {
			return "", "", err
		}
		req.Header.Set("content-type", "application/json")
		if key := os.Getenv("LLM_GATEWAY_KEY"); key != "" {
			req.Header.Set("authorization", "Bearer "+key)
		}
		res, err := http.DefaultClient.Do(req)
		if err != nil {
			return "", "", err
		}
		defer res.Body.Close()
		var out struct {
			Model   string `json:"model"`
			Tier    string `json:"x_tier"`
			Choices []struct {
				Message struct {
					Content string `json:"content"`
				} `json:"message"`
			} `json:"choices"`
		}
		if res.StatusCode != 200 {
			return "", "", fmt.Errorf("model endpoint answered %d", res.StatusCode)
		}
		if err := json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(&out); err != nil {
			return "", "", err
		}
		if len(out.Choices) == 0 || out.Tier == "offline" {
			return "", "", errors.New("no model available")
		}
		if out.Model == "" {
			out.Model = "language model"
		}
		return out.Choices[0].Message.Content, out.Model, nil
	}
}

// check accepts a model's op only when the paragraph itself supports it.
func check(t Trust, op Op) (Op, bool) {
	at := -1
	var para Para
	for i, d := range t.Docs[1:] {
		for _, p := range d.Paras {
			if p.ID == op.Para {
				at, para = i+1, p
			}
		}
	}
	if at < 0 || op.Quote == "" || !strings.Contains(para.Text, op.Quote) {
		return op, false
	}
	switch op.Kind {
	case "set":
		kind := kindOf(para.Section)
		if m := reSubstitute.FindStringSubmatch(para.Text); m != nil {
			return op, op.Value != "" && op.Value == normalise(kind, m[1])
		}
		switch kind {
		case "age":
			return op, op.Value != "" && stated(kind, op.Quote) == op.Value
		case "money":
			return op, reMoney.FindString(op.Quote) == op.Value && op.Value != ""
		case "person":
			return op, reName.MatchString(op.Value) && strings.Contains(op.Quote, op.Value)
		}
	case "remove":
		return op, reDelete.MatchString(para.Text)
	case "revoke":
		earlier := slices.ContainsFunc(t.Docs[1:at], func(d Doc) bool { return d.ID == op.Target })
		rule, ok := readAmendment(t, para)
		return op, earlier && strings.Contains(op.Quote, "revok") && (!ok || rule.Target == op.Target)
	case "restate":
		return op, strings.Contains(op.Quote, "restated")
	}
	return op, false
}

// modelOps overlays the checked model readings on the rule readings of one household.
func modelOps(ctx context.Context, t Trust, chat chatFunc) (map[string]Op, string, int, error) {
	ops := ruleOps(t)
	prompt, _ := json.Marshal(map[string]any{"trust": t.Name, "documents": t.Docs[1:]})
	ctx, cancel := context.WithTimeout(ctx, 20*time.Second)
	defer cancel()
	text, model, err := chat(ctx, string(prompt))
	if err != nil {
		return ops, "", 0, err
	}
	var reply struct {
		Operations []Op `json:"operations"`
	}
	from, to := strings.Index(text, "{"), strings.LastIndex(text, "}")
	if from < 0 || to < from {
		return ops, "", 0, errors.New("reply was not JSON")
	}
	if err := json.Unmarshal([]byte(text[from:to+1]), &reply); err != nil {
		return ops, "", 0, err
	}
	rejected := 0
	for _, op := range reply.Operations {
		if checked, ok := check(t, op); ok {
			ops[op.Para] = checked
		} else {
			rejected++
		}
	}
	return ops, model, rejected, nil
}

// readAll reads the households in parallel and says who did the reading.
func readAll(ctx context.Context, chat chatFunc) ([]map[string]Op, string, int) {
	ops := make([]map[string]Op, len(trusts))
	if chat == nil {
		for i, t := range trusts {
			ops[i] = ruleOps(t)
		}
		return ops, "Rules (no model configured)", 0
	}
	models, rejected := make([]string, len(trusts)), make([]int, len(trusts))
	var wg sync.WaitGroup
	for i, t := range trusts {
		wg.Add(1)
		go func() {
			defer wg.Done()
			var err error
			if ops[i], models[i], rejected[i], err = modelOps(ctx, t, chat); err != nil {
				models[i] = ""
			}
		}()
	}
	wg.Wait()
	answered, name, bad := 0, "", 0
	for i := range trusts {
		bad += rejected[i]
		if models[i] != "" {
			answered, name = answered+1, models[i]
		}
	}
	if answered == 0 {
		return ops, "Rules (the model call failed)", bad
	}
	by := fmt.Sprintf("Model (%s) on %d of %d households, checked by code; rules elsewhere", name, answered, len(trusts))
	return ops, by, bad
}
