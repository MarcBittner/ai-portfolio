package gw

import (
	"bufio"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"time"
)

type EvalReport struct {
	Checks   []string
	Failures []string
}

func (r *EvalReport) check(name string, ok bool, detail string) {
	if ok {
		r.Checks = append(r.Checks, name)
		return
	}
	r.Failures = append(r.Failures, name+": "+detail)
}

func call(h http.Handler, method, path, key, body string) *httptest.ResponseRecorder {
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	if key != "" {
		req.Header.Set("Authorization", "Bearer "+key)
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	return rec
}

const chatBody = `{"model":"chat-s","stream":%v,"max_tokens":12,"messages":[{"role":"system","content":"You are a billing support assistant for a metered API product."},{"role":"user","content":"why was I charged twice"}]}`

const bareBody = `{"model":"chat-s","max_tokens":6,"messages":[{"role":"user","content":"hello"}]}`

// Run exercises the gateway end to end in process with zero delays and reports each invariant.
func Run() *EvalReport {
	r := &EvalReport{}
	s := New(nil, Timing{Cooldown: time.Hour}, 0)

	rec := call(s, "POST", "/v1/chat/completions", "", fmt.Sprintf(chatBody, false))
	r.check("fail closed: no key is 401", rec.Code == 401, fmt.Sprint(rec.Code))
	rec = call(s, "POST", "/v1/chat/completions", "wrong", fmt.Sprintf(chatBody, false))
	r.check("fail closed: unknown key is 401", rec.Code == 401, fmt.Sprint(rec.Code))

	rec = call(s, "POST", "/v1/chat/completions", "demo-key-acme", fmt.Sprintf(chatBody, true))
	sc := bufio.NewScanner(rec.Body)
	chunks, done, usage := 0, false, false
	for sc.Scan() {
		l := sc.Text()
		if strings.HasPrefix(l, "data: ") {
			chunks++
			done = done || l == "data: [DONE]"
			usage = usage || strings.Contains(l, `"usage"`)
		}
	}
	r.check("OpenAI SSE stream: chunks, usage chunk, [DONE]", rec.Code == 200 && chunks > 5 && done && usage, fmt.Sprint(rec.Code, chunks, done, usage))

	rec = call(s, "POST", "/v1/messages", "demo-key-acme", `{"model":"chat-l","max_tokens":8,"stream":true,"system":"s","messages":[{"role":"user","content":"hi"}]}`)
	b := rec.Body.String()
	r.check("Anthropic SSE stream: message_start..message_stop", strings.Contains(b, "event: message_start") && strings.Contains(b, "event: content_block_delta") && strings.Contains(b, "event: message_stop"), b)

	s.M.Flush()
	first := s.M.Reconcile()
	r.check("ledger equals invoice after normal traffic", allOK(first) && len(first) == 1, fmt.Sprint(first))

	s.M.SetRedeliver(true)
	call(s, "POST", "/v1/chat/completions", "demo-key-acme", fmt.Sprintf(chatBody, false))
	s.M.Replay(10)
	r.check("duplicate delivery and replay: still exactly once", allOK(s.M.Reconcile()), fmt.Sprint(s.M.Reconcile()))
	s.M.SetDedupe(false)
	s.M.Replay(2)
	r.check("negative control: dedupe off makes reconcile fail", !allOK(s.M.Reconcile()), "reconcile stayed green with dedupe off")
	s.M.SetDedupe(true)
	s.Reset()

	for _, e := range s.R.Endpoints {
		if e.Model == "chat-s" && e.Region != "eu-north" {
			e.SetDown(true)
		}
	}
	rec = call(s, "POST", "/v1/chat/completions", "demo-key-acme", bareBody)
	r.check("failover to the only healthy region", rec.Code == 200 && rec.Header().Get("X-Route-Region") == "eu-north", rec.Header().Get("X-Route-Region"))
	for i := 0; i < 4; i++ {
		call(s, "POST", "/v1/chat/completions", "demo-key-acme", bareBody)
	}
	open := 0
	for _, e := range s.R.Endpoints {
		if e.Snapshot(time.Now()).Breaker == "open" {
			open++
		}
	}
	r.check("breaker opens on repeated failures", open == 2, fmt.Sprint(open))
	s.R.Find("chat-s@eu-north").SetDown(true)
	rec = call(s, "POST", "/v1/chat/completions", "demo-key-acme", bareBody)
	r.check("all endpoints down sheds with 503 and meters nothing", rec.Code == 503 && len(s.M.records) == 5, fmt.Sprint(rec.Code, len(s.M.records)))
	s.Reset()

	call(s, "POST", "/v1/chat/completions", "demo-key-acme", fmt.Sprintf(chatBody, false))
	rec = call(s, "POST", "/v1/chat/completions", "demo-key-acme", fmt.Sprintf(chatBody, false))
	tr := s.traces[rec.Header().Get("X-Request-Id")]
	r.check("prefix cache: second request lands on the endpoint that holds the prefix", tr != nil && tr.Event != nil && tr.Event.Cached > 0, fmt.Sprint(tr))

	rec = call(s, "GET", "/v1/usage?tenant=t-globex", "demo-key-acme", "")
	r.check("tenant isolation: reading another tenant is 403", rec.Code == 403, fmt.Sprint(rec.Code))
	req := httptest.NewRequest("POST", "/v1/chat/completions", strings.NewReader(fmt.Sprintf(chatBody, false)))
	req.Header.Set("Authorization", "Bearer demo-key-acme")
	req.Header.Set("X-Tenant-Id", "t-globex")
	rr := httptest.NewRecorder()
	s.ServeHTTP(rr, req)
	s.M.Flush()
	r.check("client-supplied tenant header is ignored", s.M.Ledger.Spent("t-globex") == 0 && s.M.Ledger.Spent("t-acme") > 0, "billed the wrong tenant")

	capped := 0
	for i := 0; i < 20 && capped == 0; i++ {
		rec = call(s, "POST", "/v1/chat/completions", "demo-key-globex", strings.Replace(fmt.Sprintf(chatBody, false), "chat-s", "chat-l", 1))
		s.M.Flush()
		if rec.Code == 402 {
			capped = i
		}
	}
	r.check("prepaid cap stops a tenant", capped > 0, "never capped")

	pico := 0
	for i := 0; i < 5; i++ {
		if call(s, "POST", "/v1/chat/completions", "demo-key-pico", fmt.Sprintf(chatBody, false)).Code == 429 {
			pico++
		}
	}
	r.check("rate limit: burst of 3 then 429", pico == 2, fmt.Sprint(pico))

	return r
}

func allOK(rs []Recon) bool {
	for _, x := range rs {
		if !x.OK {
			return false
		}
	}
	return true
}
