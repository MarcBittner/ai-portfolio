package main

import (
	"context"
	_ "embed"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"strconv"
	"strings"
	"time"

	"loadreview/internal/llm"
	"loadreview/internal/review"
	"loadreview/internal/sim"
)

//go:embed web/index.html
var page []byte

const system = "You are reviewing a GraphQL gateway that publishes events to Kafka. Reply with ONE JSON object only: " +
	`{"changes":{"<name>":<value>},"reason":"<one short sentence>"}. ` +
	"Use only the allowed names and values. Choose the fewest changes that fix every failing SLO. Do not state numbers that are not in the facts."

func facts(sc sim.Scenario, r sim.Result) string {
	c := sc.Start
	var f []string
	for _, k := range r.Checks {
		state := "ok"
		if !k.Pass {
			state = "FAILING"
		}
		f = append(f, fmt.Sprintf("%s=%v (limit %v, %s)", k.Name, k.Got, k.Limit, state))
	}
	return fmt.Sprintf("Scenario: %s Config: dataloader=%t, offer_cache=%t, pool_size=%d, consumers=%d, partitions=%d, async_notify=%t, partition_key=%s, rebalance=%s. "+
		"Consumer calls the email vendor for each record unless async_notify. Rollout steps during test: %d. Backend calls per request: %v. Hottest partition share: %v. Measured: %s.\nAllowed: %s",
		sc.Story, c.Dataloader, c.OfferCache, c.PoolSize, c.Consumers, c.Partitions, c.AsyncNotify, c.Key, c.Rebalance,
		len(sc.Deploys), r.CallsPerReq, r.HotShareSeen, strings.Join(f, "; "), review.Allowed())
}

type request struct {
	Scenario  string         `json:"scenario"`
	Source    string         `json:"source"`
	Changes   review.Changes `json:"changes"`
	Proposer  string         `json:"proposer"`
	Approver  string         `json:"approver"`
	AckOneWay bool           `json:"ack_one_way"`
}

type server struct {
	llm *llm.Client
	log review.Log
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func decode(w http.ResponseWriter, r *http.Request) (request, sim.Scenario, bool) {
	var q request
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil {
		fail(w, 400, "bad request")
		return q, sim.Scenario{}, false
	}
	sc, ok := sim.ScenarioByID(q.Scenario)
	if !ok {
		fail(w, 404, "unknown scenario")
	}
	return q, sc, ok
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func (s *server) routes() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		_, _ = w.Write(page)
	})
	m.HandleFunc("GET /api/scenarios", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, sim.Scenarios()) })
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) {
		rows, ok := review.Eval()
		reply(w, 200, map[string]any{"rows": rows, "pass": ok})
	})
	m.HandleFunc("GET /api/audit", func(w http.ResponseWriter, _ *http.Request) {
		es := s.log.Entries()
		reply(w, 200, map[string]any{"entries": es, "chain_ok": review.Verify(es)})
	})
	m.HandleFunc("POST /api/run", func(w http.ResponseWriter, r *http.Request) {
		_, sc, ok := decode(w, r)
		if ok {
			reply(w, 200, sim.Run(sc, sc.Start))
		}
	})
	m.HandleFunc("POST /api/propose", s.propose)
	m.HandleFunc("POST /api/approve", func(w http.ResponseWriter, r *http.Request) {
		q, sc, ok := decode(w, r)
		if !ok {
			return
		}
		e, err := s.log.Approve(sc, q.Changes, q.Proposer, q.Approver, q.AckOneWay)
		if err != nil {
			fail(w, 409, err.Error())
			return
		}
		cfg, _ := review.Apply(sc.Start, e.Changes)
		reply(w, 200, map[string]any{"entry": e, "helm_values": review.HelmValues(cfg)})
	})
	return m
}

func (s *server) propose(w http.ResponseWriter, r *http.Request) {
	q, sc, ok := decode(w, r)
	if !ok {
		return
	}
	var p llm.Proposal
	switch q.Source {
	case "model":
		ctx, cancel := context.WithTimeout(r.Context(), 100*time.Second)
		defer cancel()
		var err error
		p, err = s.llm.Propose(ctx, system, facts(sc, sim.Run(sc, sc.Start)), visitor(r))
		if err == nil {
			_, err = review.Apply(sc.Start, p.Changes)
		}
		if err != nil {
			ch, why := review.Rules(sc, sc.Start)
			label := "deterministic rules, not a model (" + err.Error() + ")"
			p = llm.Proposal{Changes: ch, Reason: why, Tier: "rules", Label: label, Raw: p.Raw}
		}
	case "rules":
		ch, why := review.Rules(sc, sc.Start)
		p = llm.Proposal{Changes: ch, Reason: why, Tier: "rules", Label: "deterministic rules advisor, not a model"}
	case "consumers":
		p = llm.Proposal{Changes: review.Changes{"consumers": 12}, Reason: "the usual first reaction to lag", Tier: "manual", Label: "fixed example: just add consumers"}
	default:
		fail(w, 400, "unknown source")
		return
	}
	cfg, err := review.Apply(sc.Start, p.Changes)
	if err != nil {
		fail(w, 422, err.Error())
		return
	}
	reply(w, 200, map[string]any{"proposal": p, "result": sim.Run(sc, cfg), "record": review.Record(p.Changes)})
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "eval":
			rows, ok := review.Eval()
			for _, r := range rows {
				fmt.Printf("%-16s %-26s want_pass=%-5t got_pass=%-5t ok=%t\n", r.Scenario, r.Case, r.Want, r.Got, r.OK)
			}
			if !ok {
				os.Exit(1)
			}
			return
		case "healthcheck":
			res, err := http.Get("http://127.0.0.1:" + port + "/health")
			if err != nil || res.StatusCode != 200 {
				os.Exit(1)
			}
			return
		}
	}
	secs, err := strconv.Atoi(os.Getenv("LLM_TIMEOUT"))
	if err != nil || secs <= 0 {
		secs = 90
	}
	s := &server{llm: llm.New(os.Getenv("LLM_GATEWAY_URL"), time.Duration(secs)*time.Second)}
	srv := &http.Server{Addr: ":" + port, Handler: s.routes(), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
