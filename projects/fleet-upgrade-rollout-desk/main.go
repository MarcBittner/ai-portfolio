// Command fleetdesk runs a fleet-wide library upgrade with agents, owner review and gated rollout.
package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"time"
)

//go:embed web/index.html
var page []byte

func send(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func (d *Desk) state(msg string) map[string]any {
	counts := map[string]int{}
	waiting := map[string]int{}
	for _, t := range teams {
		waiting[t] = 0
	}
	for _, s := range d.svc {
		counts[s.Status]++
		if s.Status == stReview {
			waiting[s.Team]++
		}
	}
	log := make([]Event, 0, 15)
	for i := len(d.log) - 1; i >= 0 && len(log) < 15; i-- {
		log = append(log, d.log[i])
	}
	return map[string]any{"message": msg, "services": d.svc, "counts": counts, "teams": teams, "waiting": waiting, "log": log}
}

func (d *Desk) detail(s *Service) map[string]any {
	after := s.After
	if after == "" {
		after = s.Before
	}
	return map[string]any{"service": s, "diff": diff(s.Before, after), "checks": s.Checks, "token": s.Token, "rollout": s.Rollout, "flags": s.Flags, "slo": sloErrorRate}
}

func handler(d *Desk) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { send(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_, _ = w.Write(page)
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) {
		d.mu.Lock()
		defer d.mu.Unlock()
		send(w, 200, d.state(""))
	})
	withService := func(f func(http.ResponseWriter, *http.Request, *Service)) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			d.mu.Lock()
			defer d.mu.Unlock()
			s := d.byID[r.PathValue("name")]
			if s == nil {
				send(w, 404, map[string]string{"error": "no such service"})
				return
			}
			f(w, r, s)
		}
	}
	mux.HandleFunc("GET /api/services/{name}", withService(func(w http.ResponseWriter, _ *http.Request, s *Service) { send(w, 200, d.detail(s)) }))
	act := func(path string, f func(*http.Request) (string, error)) {
		mux.HandleFunc("POST "+path, func(w http.ResponseWriter, r *http.Request) {
			d.mu.Lock()
			defer d.mu.Unlock()
			msg, err := f(r)
			if err != nil {
				send(w, 409, map[string]string{"error": err.Error()})
				return
			}
			send(w, 200, d.state(msg))
		})
	}
	act("/api/reset", func(*http.Request) (string, error) { d.reset(); return "Fleet reset.", nil })
	act("/api/run", func(*http.Request) (string, error) { d.run(); return "Agents finished.", nil })
	act("/api/rollout", func(*http.Request) (string, error) { d.rollout(); return "Rollout finished.", nil })
	act("/api/repair-all", func(*http.Request) (string, error) {
		return fmt.Sprintf("Agents opened %d repair pull requests.", d.repairAll()), nil
	})
	act("/api/approve/{team}", func(r *http.Request) (string, error) {
		return fmt.Sprintf("Approved %d changes.", d.approve(r.PathValue("team"), "")), nil
	})
	act("/api/misuse/{kind}", func(r *http.Request) (string, error) { return d.misuse(r.PathValue("kind")) })
	one := func(path string, f func(*Service) error) {
		mux.HandleFunc("POST /api/services/{name}/"+path, withService(func(w http.ResponseWriter, _ *http.Request, s *Service) {
			if err := f(s); err != nil {
				send(w, 409, map[string]string{"error": err.Error()})
				return
			}
			send(w, 200, d.detail(s))
		}))
	}
	one("approve", func(s *Service) error {
		if d.approve("", s.Name) == 0 {
			return fmt.Errorf("there is no open change to approve")
		}
		return nil
	})
	one("send-back", d.sendBack)
	one("repair", d.repair)
	// The model call runs without the lock so a slow model cannot stall other visitors.
	mux.HandleFunc("POST /api/services/{name}/model", func(w http.ResponseWriter, r *http.Request) {
		d.mu.Lock()
		s := d.byID[r.PathValue("name")]
		if s == nil || s.Status != stPerson {
			d.mu.Unlock()
			send(w, 409, map[string]string{"error": "the model is only asked about changes the rules could not make"})
			return
		}
		src := s.Before
		d.mu.Unlock()
		out, model, err := askModel(r.Context(), src)
		d.mu.Lock()
		defer d.mu.Unlock()
		if s != d.byID[s.Name] || s.Status != stPerson {
			send(w, 409, map[string]string{"error": "the service changed while the model was working"})
			return
		}
		switch {
		case err != nil:
			s.Note = err.Error() + "; the " + s.Team + " team has it"
		case d.openPR(s, out, []string{"Written by model " + model + " and passed the same checks as every change."}) == nil:
			d.note(agentID+" for "+ownerID, "model fix for "+s.Name+" passed the checks", true)
		default:
			s.Note = "model answer rejected by the checks (" + s.Note + "); the " + s.Team + " team has it"
			d.note("checks", "rejected the model's answer for "+s.Name, false)
		}
		send(w, 200, d.detail(s))
	})
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(newDesk()), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
