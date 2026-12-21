package portal

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strings"
)

func str(a Args, k string) string {
	s, _ := a[k].(string)
	return s
}

func num(a Args, k string) int {
	switch v := a[k].(type) {
	case int:
		return v
	case float64:
		return int(v)
	}
	return 0
}

func nightObj(n Night) map[string]any {
	return map[string]any{
		"__typename": "Night", "date": n.Date, "latencyMin": n.LatencyMin, "awakeMin": n.AwakeMin,
		"sleepMin": n.SleepMin, "timeInBedMin": n.TimeInBedMin, "mood": n.Mood, "efficiency": n.Efficiency(),
	}
}

func summaryObj(s Summary) map[string]any {
	return map[string]any{
		"__typename": "Summary", "nights": s.Nights, "avgEfficiency": s.AvgEfficiency, "avgLatency": s.AvgLatency,
		"avgSleepMin": s.AvgSleepMin, "lowStreak": s.LowStreak, "stage": s.Stage, "advice": s.Advice, "windowChange": s.WindowChange,
	}
}

func patientObj(p *Patient) map[string]any {
	return map[string]any{
		"__typename": "Patient", "id": p.ID, "name": p.Name, "program": p.Program, "windowMin": p.WindowMin,
		"reviewRequested": p.ReviewRequest, "clinicianNotes": strs(p.ClinicianNotes),
		"nights": Lazy(func(a Args) any {
			ns := p.Nights
			if l := num(a, "last"); l > 0 && l < len(ns) {
				ns = ns[len(ns)-l:]
			}
			out := make([]any, len(ns))
			for i, n := range ns {
				out[i] = nightObj(n)
			}
			return out
		}),
		"summary": Lazy(func(Args) any { return summaryObj(Summarize(p.Nights)) }),
	}
}

func strs(in []string) []any {
	out := make([]any, len(in))
	for i, s := range in {
		out[i] = s
	}
	return out
}

func NewSchema(st *Store) *Schema {
	return &Schema{
		Query: map[string]Resolver{
			"patients": func(Args) (any, error) {
				ps := st.Patients()
				out := make([]any, len(ps))
				for i, p := range ps {
					out[i] = patientObj(p)
				}
				return out, nil
			},
			"patient": func(a Args) (any, error) {
				p, err := st.Patient(str(a, "id"))
				if err != nil {
					return nil, err
				}
				return patientObj(p), nil
			},
			"clinicQueue": func(Args) (any, error) {
				q := st.Queue()
				out := make([]any, len(q))
				for i, it := range q {
					out[i] = map[string]any{"__typename": "QueueItem", "reason": it.Reason, "severity": it.Severity, "patient": patientObj(it.Patient)}
				}
				return out, nil
			},
		},
		Mutation: map[string]Resolver{
			"logNight": func(a Args) (any, error) {
				p, err := st.LogNight(str(a, "patientId"), Night{
					Date: str(a, "date"), LatencyMin: num(a, "latencyMin"), AwakeMin: num(a, "awakeMin"),
					SleepMin: num(a, "sleepMin"), TimeInBedMin: num(a, "timeInBedMin"), Mood: num(a, "mood"),
				})
				if err != nil {
					return nil, err
				}
				return patientObj(p), nil
			},
			"requestReview": func(a Args) (any, error) {
				p, err := st.RequestReview(str(a, "patientId"))
				if err != nil {
					return nil, err
				}
				return patientObj(p), nil
			},
			"resolveReview": func(a Args) (any, error) {
				p, err := st.ResolveReview(str(a, "patientId"), str(a, "note"))
				if err != nil {
					return nil, err
				}
				return patientObj(p), nil
			},
		},
	}
}

type Server struct {
	Schema *Schema
	Static string
}

func NewServer(st *Store, static string) *Server {
	return &Server{Schema: NewSchema(st), Static: static}
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/health", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprint(w, `{"status":"ok"}`)
	})
	mux.HandleFunc("/graphql", s.graphql)
	mux.HandleFunc("/", s.static)
	return mux
}

func (s *Server) graphql(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "POST a JSON body with query and variables", http.StatusMethodNotAllowed)
		return
	}
	var req struct {
		Query     string         `json:"query"`
		Variables map[string]any `json:"variables"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(&req); err != nil {
		http.Error(w, "body is not valid JSON", http.StatusBadRequest)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(s.Schema.Execute(req.Query, req.Variables))
}

func (s *Server) static(w http.ResponseWriter, r *http.Request) {
	clean := filepath.Clean("/" + strings.TrimPrefix(r.URL.Path, "/"))
	p := filepath.Join(s.Static, clean)
	if st, err := os.Stat(p); err != nil || st.IsDir() {
		p = filepath.Join(s.Static, "index.html")
	}
	http.ServeFile(w, r, p)
}
