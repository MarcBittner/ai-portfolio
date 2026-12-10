// Package assist uses a model to read plain-language requests and to draft customer updates.
// Code checks every answer; a rejected or missing answer falls back to rules, and says so.
package assist

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"regexp"
	"strconv"
	"strings"
	"time"

	"multi-provider-gpu-fleet-console/internal/fleet"
)

type Model struct {
	URL     string
	Timeout time.Duration
}

type Source struct {
	By    string `json:"by"` // "model" or "rules"
	Label string `json:"label"`
}

func (m Model) chat(ctx context.Context, visitor, system, prompt string, maxTokens int) (string, string, error) {
	if m.URL == "" {
		return "", "", errors.New("no model configured")
	}
	ctx, cancel := context.WithTimeout(ctx, m.Timeout)
	defer cancel()
	body, _ := json.Marshal(map[string]any{
		"messages":   []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt}},
		"max_tokens": maxTokens, "temperature": 0,
	})
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimRight(m.URL, "/")+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return "", "", err
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return "", "", errors.New("the model did not answer in time")
	}
	defer res.Body.Close()
	if res.StatusCode != 200 {
		return "", "", fmt.Errorf("the model service returned %d", res.StatusCode)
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
	if err := json.NewDecoder(res.Body).Decode(&d); err != nil || len(d.Choices) == 0 {
		return "", "", errors.New("unreadable model reply")
	}
	if d.Tier == "offline" {
		return "", "", errors.New("no live model is available")
	}
	label := d.Label
	if label == "" {
		label = "live model"
	}
	return d.Choices[0].Message.Content, label, nil
}

var (
	gpuRe   = regexp.MustCompile(`(?i)\b([HA]100)s?\b`)
	countRe = regexp.MustCompile(`(?i)\b(\d{1,3})\s*(?:x\s*)?(?:[HA]100s?|gpus?)\b`)
	hoursRe = regexp.MustCompile(`(?i)\b(\d{1,3})[\s-]*(?:hours?|hrs?|h)\b`)
	numRe   = regexp.MustCompile(`\d+(?:\.\d+)?`)
)

// Rules is the no-model reading of a request.
func Rules(text string, datasets []string) (fleet.Spec, error) {
	s := fleet.Spec{Hours: 8}
	if m := gpuRe.FindStringSubmatch(text); m != nil {
		s.GPU = strings.ToUpper(m[1])
	}
	if m := countRe.FindStringSubmatch(text); m != nil {
		s.Count, _ = strconv.Atoi(m[1])
	}
	if m := hoursRe.FindStringSubmatch(text); m != nil {
		s.Hours, _ = strconv.Atoi(m[1])
	}
	low := strings.ToLower(text)
	for _, d := range datasets {
		if strings.Contains(low, d) || strings.Contains(low, strings.ReplaceAll(d, "-", " ")) {
			s.Dataset = d
		}
	}
	if s.GPU == "" || s.Count == 0 {
		return s, errors.New(`say how many GPUs and which kind, for example "16 H100s for 8 hours on speech-corpus"`)
	}
	return s, nil
}

// Check rejects a model reading that is not backed by the words of the request.
func Check(reply, text string, datasets []string) (fleet.Spec, error) {
	var s fleet.Spec
	a, b := strings.Index(reply, "{"), strings.LastIndex(reply, "}")
	if a < 0 || b < a || json.Unmarshal([]byte(reply[a:b+1]), &s) != nil {
		return s, errors.New("reply was not the requested JSON")
	}
	s.GPU = strings.TrimSuffix(strings.ToUpper(s.GPU), "S")
	if !strings.Contains(strings.ToUpper(text), s.GPU) || (s.GPU != "H100" && s.GPU != "A100") {
		return s, errors.New("GPU type is not in the request")
	}
	said := map[string]bool{}
	for _, n := range numRe.FindAllString(gpuRe.ReplaceAllString(text, " "), -1) {
		said[n] = true
	}
	if !said[strconv.Itoa(s.Count)] {
		return s, errors.New("GPU count is not in the request")
	}
	if !said[strconv.Itoa(s.Hours)] {
		if hoursRe.MatchString(text) {
			return s, errors.New("hours do not match the request")
		}
		s.Hours = 8
	}
	r, _ := Rules(text, datasets)
	if s.Dataset != r.Dataset {
		return s, errors.New("dataset does not match the request")
	}
	return s, nil
}

func (m Model) Read(ctx context.Context, visitor, text string, datasets []string) (fleet.Spec, Source, error) {
	system := `Read the request and reply with one line of JSON only, in this shape: {"gpu":"A100","count":4,"hours":2,"dataset":""}. gpu is H100 or A100. dataset is one of ` + strings.Join(datasets, ", ") + `, or "" if none is named.`
	reply, label, err := m.chat(ctx, visitor, system, text, 60)
	if err == nil {
		var s fleet.Spec
		if s, err = Check(reply, text, datasets); err == nil {
			return s, Source{"model", label}, nil
		}
		err = fmt.Errorf("model answer rejected: %w", err)
	}
	s, rerr := Rules(text, datasets)
	return s, Source{"rules", err.Error()}, rerr
}

func facts(p fleet.Page) string {
	state := "We have not changed anything yet."
	if p.Handled {
		state = "The node is cordoned, so no new work will land on it."
	}
	return fmt.Sprintf("Node %s in cluster %s. Cause: %s. Started %d minutes ago. %s", p.Node, p.Cluster, p.Cause, p.First, state)
}

// Grounded is false when the draft has a number the facts do not.
func Grounded(draft, facts string) bool {
	have := map[string]bool{}
	for _, n := range numRe.FindAllString(facts, -1) {
		have[n] = true
	}
	for _, n := range numRe.FindAllString(draft, -1) {
		if !have[n] {
			return false
		}
	}
	return true
}

// Update drafts the message to the customer about one alert.
func (m Model) Update(ctx context.Context, visitor string, p fleet.Page) (string, Source) {
	f := facts(p)
	reply, label, err := m.chat(ctx, visitor,
		"You write status updates to a customer. Write two short plain sentences. Start with: On node "+p.Node+", Use only the facts given. Add no numbers or promises.", f, 90)
	reply = strings.TrimSpace(reply)
	if err == nil {
		switch {
		case !strings.Contains(reply, p.Node) && !strings.Contains(reply, p.Cluster):
			err = errors.New("draft rejected: it does not name the node or cluster")
		case !Grounded(reply, f):
			err = errors.New("draft rejected: it contains a number that is not in the facts")
		case !strings.HasSuffix(reply, "."):
			err = errors.New("draft rejected: it was cut off")
		default:
			return reply, Source{"model", label}
		}
	}
	return fmt.Sprintf("We are looking into a problem on node %s. %s", p.Node, f), Source{"rules", err.Error()}
}
