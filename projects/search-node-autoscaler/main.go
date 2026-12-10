// Command searchscale serves the search node autoscaler demo.
package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"searchscale/internal/llm"
	"searchscale/internal/scale"
)

//go:embed web
var web embed.FS

const explainSystem = "You are the on-call engineer for a search cluster's autoscaler. In at most 50 words, tell a teammate why the controller took this action at this minute and what happens next. Use only the facts given. Do not invent numbers."

const summarySystem = "You review an autoscaler run for a search cluster. In at most 60 words: sentence 1 restates the fact 'Latency on target the whole run' exactly as given; sentence 2 compares the autoscaled cost with the always-on cost; sentence 3 gives the suggested change from the facts. Use only the facts given. Do not invent numbers or other changes."

type request struct {
	Scenario string        `json:"scenario"`
	Policy   *scale.Policy `json:"policy"`
	Minute   int           `json:"minute"`
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func read(w http.ResponseWriter, r *http.Request) (scale.Scenario, request, bool) {
	var q request
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&q); err != nil {
		fail(w, 400, "request body is not valid")
		return scale.Scenario{}, q, false
	}
	sc, found := scale.Find(q.Scenario)
	if !found {
		fail(w, 404, "unknown scenario")
		return sc, q, false
	}
	if q.Policy != nil {
		if err := scale.Check(*q.Policy); err != nil {
			fail(w, 400, err.Error())
			return sc, q, false
		}
		sc.Policy = *q.Policy
	}
	return sc, q, true
}

func visitor(r *http.Request) string {
	v, _, _ := strings.Cut(r.Header.Get("x-forwarded-for"), ",")
	return v
}

func summaryFacts(s scale.Summary) string {
	return fmt.Sprintf("Scenario %s, target p95 %.0f ms. %s Worst p95 %d ms. Scale-ups %d, scale-downs %d, blocked minutes %d. Peak nodes %d, final nodes %d, floor %d nodes because %s. Autoscaled cost %.2f USD against %.2f USD for %d nodes all the time, saving %.2f USD. Shards moved %.1f GB. Suggested change: %s.",
		s.ScenarioName, s.TargetP95Ms, overSentence(s), s.WorstP95Ms, s.ScaleUps, s.ScaleDowns, s.Blocked, s.PeakNodes, s.FinalNodes, s.FloorNodes, s.FloorReason, s.CostUSD, s.StaticCostUSD, s.StaticNodes, s.SavedVsStatic, s.MovedGB, s.Suggestion)
}

func overSentence(s scale.Summary) string {
	return fmt.Sprintf("Over target in %d of %d minutes.", s.MinutesOver, s.DurationMin)
}

// requireSentence keeps a model reply only if it repeats the controller's own verdict, which a small model tends to flip.
func requireSentence(a llm.Answer, sentence, fallback string) llm.Answer {
	if a.Source == "model" && !strings.Contains(strings.ToLower(a.Text), strings.ToLower(strings.TrimSuffix(sentence, "."))) {
		return llm.Answer{Text: fallback, Source: "template", Tier: "offline", Label: "deterministic template (model reply rejected: it did not repeat the minutes over target)"}
	}
	return a
}

func summaryTemplate(s scale.Summary) string {
	t := fmt.Sprintf("%s Worst p95 %d ms against a %.0f ms target. The run cost %.2f USD against %.2f USD for %d nodes all the time.", overSentence(s), s.WorstP95Ms, s.TargetP95Ms, s.CostUSD, s.StaticCostUSD, s.StaticNodes)
	return t + " Suggested change: " + s.Suggestion + "."
}

func handler(model *llm.Client) http.Handler {
	mux := http.NewServeMux()
	static, _ := fs.Sub(web, "web")
	mux.Handle("GET /", http.FileServerFS(static))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/scenarios", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, scale.Scenarios()) })
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, scale.Eval()) })
	mux.HandleFunc("POST /api/run", func(w http.ResponseWriter, r *http.Request) {
		if sc, _, ok := read(w, r); ok {
			reply(w, 200, map[string]any{"run": scale.Simulate(sc), "resource": scale.Resource(sc), "policy": sc.Policy})
		}
	})
	mux.HandleFunc("POST /api/explain", func(w http.ResponseWriter, r *http.Request) {
		sc, q, ok := read(w, r)
		if !ok {
			return
		}
		run := scale.Simulate(sc)
		if q.Minute < 0 || q.Minute >= len(run.Decisions) {
			fail(w, 404, "no decision at that minute")
			return
		}
		d := run.Decisions[q.Minute]
		facts := scale.Facts(sc, d)
		reply(w, 200, map[string]any{"facts": facts, "answer": model.Ask(r.Context(), explainSystem, facts, facts, d.Reason, visitor(r), 120)})
	})
	mux.HandleFunc("POST /api/summary", func(w http.ResponseWriter, r *http.Request) {
		sc, _, ok := read(w, r)
		if !ok {
			return
		}
		s := scale.Simulate(sc).Summary
		facts := summaryFacts(s)
		fallback := summaryTemplate(s)
		a := requireSentence(model.Ask(r.Context(), summarySystem, facts, facts, fallback, visitor(r), 140), overSentence(s), fallback)
		reply(w, 200, map[string]any{"facts": facts, "answer": a})
	})
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "healthcheck":
			resp, err := (&http.Client{Timeout: 3 * time.Second}).Get("http://127.0.0.1:" + port + "/health")
			if err != nil || resp.StatusCode != 200 {
				os.Exit(1)
			}
		case "eval":
			failed := false
			for _, c := range scale.Eval() {
				fmt.Printf("%v  %s (want %s, got %s)\n", c.Pass, c.Name, c.Want, c.Got)
				failed = failed || !c.Pass
			}
			if failed {
				os.Exit(1)
			}
		default:
			log.Fatalf("unknown command %q", os.Args[1])
		}
		return
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(llm.New(os.Getenv("LLM_GATEWAY_URL"))), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
