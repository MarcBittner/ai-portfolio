package gw

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"time"
)

type Request struct {
	Workspace string `json:"workspace"`
	Dataset   string `json:"dataset"`
	Language  string `json:"language"`
	Ask       string `json:"ask"`
}

type Result struct {
	Allowed    bool     `json:"allowed"`
	Mode       string   `json:"mode"`
	Reason     string   `json:"reason"`
	Sent       string   `json:"sent"`
	SentBytes  int      `json:"sentBytes"`
	Code       string   `json:"code"`
	Drafted    string   `json:"draftedBy"`
	LeakCheck  string   `json:"leakCheck"`
	AuditID    int      `json:"auditId"`
	Masked     []string `json:"maskedColumns"`
	SentSHA256 string   `json:"sentSha256"`
}

type AuditEntry struct {
	ID        int       `json:"id"`
	Time      time.Time `json:"time"`
	Workspace string    `json:"workspace"`
	Dataset   string    `json:"dataset"`
	Mode      string    `json:"mode"`
	Allowed   bool      `json:"allowed"`
	SentBytes int       `json:"sentBytes"`
	SentSHA   string    `json:"sentSha256"`
	Leak      string    `json:"leakCheck"`
}

type Gateway struct {
	mu         sync.Mutex
	workspaces map[string]*Workspace
	order      []string
	datasets   map[string]*Dataset
	audit      []AuditEntry
	LLMURL     string
	Client     *http.Client
}

func New(llmURL string) *Gateway {
	g := &Gateway{workspaces: map[string]*Workspace{}, datasets: Datasets(), LLMURL: llmURL}
	g.Client = &http.Client{Timeout: 20 * time.Second}
	for _, w := range []Workspace{
		{"clinical-research", "Clinical research", ModeOff, false, "Customer policy forbids AI on patient data"},
		{"ops-analytics", "Operations analytics", ModeSchemaOnly, true, "AI may see structure, never values"},
		{"growth-experiments", "Growth experiments", ModeRedacted, true, "AI may see masked sample rows"},
	} {
		w := w
		g.workspaces[w.ID] = &w
		g.order = append(g.order, w.ID)
	}
	return g
}

func (g *Gateway) Workspaces() []Workspace {
	g.mu.Lock()
	defer g.mu.Unlock()
	out := []Workspace{}
	for _, id := range g.order {
		out = append(out, *g.workspaces[id])
	}
	return out
}

func (g *Gateway) SetMode(id, mode string) error {
	g.mu.Lock()
	defer g.mu.Unlock()
	w, ok := g.workspaces[id]
	if !ok {
		return fmt.Errorf("unknown workspace %q", id)
	}
	if !ValidMode(mode) {
		return fmt.Errorf("unknown mode %q", mode)
	}
	w.Mode = mode
	return nil
}

func (g *Gateway) Audit() []AuditEntry {
	g.mu.Lock()
	defer g.mu.Unlock()
	return append([]AuditEntry{}, g.audit...)
}

func (g *Gateway) Datasets() []Dataset {
	out := []Dataset{}
	for _, n := range []string{"clinic_visits", "survey_responses"} {
		d := *g.datasets[n]
		d.Rows = nil
		out = append(out, d)
	}
	return out
}

func BuildContext(d *Dataset, mode string) (string, []string) {
	var b strings.Builder
	masked := []string{}
	fmt.Fprintf(&b, "dataset %s\ncolumns:\n", d.Name)
	for _, c := range d.Columns {
		fmt.Fprintf(&b, "  %s (%s)\n", c.Name, c.Type)
		if c.Tag == "pii" {
			masked = append(masked, c.Name)
		}
	}
	if mode == ModeRedacted {
		b.WriteString("sample rows:\n")
		for i, r := range d.Rows {
			if i >= 3 {
				break
			}
			cells := make([]string, len(r))
			for j, v := range r {
				if d.Columns[j].Tag == "pii" {
					cells[j] = "<masked>"
				} else {
					cells[j] = v
				}
			}
			b.WriteString("  " + strings.Join(cells, ", ") + "\n")
		}
	}
	return b.String(), masked
}

func (g *Gateway) Leaks(d *Dataset, text string) []string {
	hits := []string{}
	for _, r := range d.Rows {
		for j, v := range r {
			if d.Columns[j].Tag == "pii" && strings.Contains(text, v) {
				hits = append(hits, v)
			}
		}
	}
	return hits
}

func (g *Gateway) Assist(rq Request) (Result, int) {
	g.mu.Lock()
	w, ok := g.workspaces[rq.Workspace]
	var ws Workspace
	if ok {
		ws = *w
	}
	d := g.datasets[rq.Dataset]
	g.mu.Unlock()
	if !ok || d == nil {
		return Result{Reason: "unknown workspace or dataset"}, http.StatusNotFound
	}
	if rq.Language != "r" && rq.Language != "python" {
		rq.Language = "python"
	}
	dec := Decide(ws)
	res := Result{Allowed: dec.Allowed, Mode: dec.Mode, Reason: dec.Reason, Masked: []string{}}
	if !dec.Allowed {
		res.LeakCheck = "not needed, nothing left the workspace"
		res.AuditID = g.record(rq, res)
		return res, http.StatusForbidden
	}
	ctx, masked := BuildContext(d, dec.Mode)
	res.Masked = masked
	prompt := fmt.Sprintf("You write %s for a data scientist.\nRequest: %s\n%s", rq.Language, rq.Ask, ctx)
	res.Sent = prompt
	res.SentBytes = len(prompt)
	sum := sha256.Sum256([]byte(prompt))
	res.SentSHA256 = hex.EncodeToString(sum[:8])
	if hits := g.Leaks(d, prompt); len(hits) > 0 {
		res.Allowed = false
		res.Reason = "blocked at the gateway: sensitive values found in the outbound prompt"
		res.LeakCheck = fmt.Sprintf("FAILED, %d sensitive values", len(hits))
		res.Sent = ""
		res.AuditID = g.record(rq, res)
		return res, http.StatusUnprocessableEntity
	}
	res.LeakCheck = "passed, no sensitive value in the prompt"
	res.Code, res.Drafted = g.draft(rq, d, prompt)
	res.AuditID = g.record(rq, res)
	return res, http.StatusOK
}

func (g *Gateway) record(rq Request, r Result) int {
	g.mu.Lock()
	defer g.mu.Unlock()
	id := len(g.audit) + 1
	g.audit = append(g.audit, AuditEntry{id, time.Now().UTC(), rq.Workspace, rq.Dataset, r.Mode, r.Allowed, r.SentBytes, r.SentSHA256, r.LeakCheck})
	if len(g.audit) > 200 {
		g.audit = g.audit[1:]
	}
	return id
}

func (g *Gateway) draft(rq Request, d *Dataset, prompt string) (string, string) {
	if g.LLMURL != "" {
		if out, err := g.live(prompt); err == nil {
			return out, "live model"
		}
	}
	return Scripted(rq, d), "scripted stand-in"
}

func (g *Gateway) live(prompt string) (string, error) {
	body, _ := json.Marshal(map[string]any{"messages": []map[string]string{{"role": "user", "content": prompt}}})
	resp, err := g.Client.Post(strings.TrimRight(g.LLMURL, "/")+"/v1/chat/completions", "application/json", bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	var out struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if resp.StatusCode != 200 || json.Unmarshal(raw, &out) != nil || len(out.Choices) == 0 {
		return "", fmt.Errorf("gateway status %d", resp.StatusCode)
	}
	return out.Choices[0].Message.Content, nil
}

func Scripted(rq Request, d *Dataset) string {
	num, grp := "", ""
	for _, c := range d.Columns {
		if c.Tag == "pii" {
			continue
		}
		if c.Type == "number" && num == "" {
			num = c.Name
		}
		if c.Type == "string" && grp == "" {
			grp = c.Name
		}
	}
	if rq.Language == "r" {
		return fmt.Sprintf("library(dplyr)\n\n%s |>\n  group_by(%s) |>\n  summarise(mean_%s = mean(%s), n = n())\n", d.Name, grp, num, num)
	}
	return fmt.Sprintf("import pandas as pd\n\ndf = pd.read_csv(%q)\nprint(df.groupby(%q)[%q].agg([\"mean\", \"count\"]))\n", d.Name+".csv", grp, num)
}
