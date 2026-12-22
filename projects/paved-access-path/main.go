package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"
)

//go:embed static
var static embed.FS

type state struct {
	Engineers []Engineer `json:"engineers"`
	Resources []Resource `json:"resources"`
	Leases    []Lease    `json:"leases"`
	Services  []*Service `json:"services"`
	Classes   []Class    `json:"classes"`
	Log       []Entry    `json:"log"`
	BrokenAt  int        `json:"logBrokenAt"`
}

func (b *Broker) snapshot() []byte {
	b.mu.Lock()
	defer b.mu.Unlock()
	leases := []Lease{}
	for _, l := range b.leases {
		if l.State == "active" && !b.now().Before(l.Expires) {
			l.State = "expired"
		}
		leases = append(leases, *l)
	}
	res := make([]Resource, len(resources))
	copy(res, resources)
	out, err := json.Marshal(state{engineers, res, leases, b.services, classes(b.services), append([]Entry{}, b.log...), verifyLog(b.log)})
	if err != nil {
		panic(err)
	}
	return out
}

type input struct {
	Engineer string `json:"engineer"`
	Resource string `json:"resource"`
	Reason   string `json:"reason"`
	Minutes  int    `json:"minutes"`
	Lease    string `json:"lease"`
	Approver string `json:"approver"`
	Service  string `json:"service"`
	Action   string `json:"action"`
}

func handler(b *Broker) http.Handler {
	mux := http.NewServeMux()
	reply := func(w http.ResponseWriter, code int, message string) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		json.NewEncoder(w).Encode(map[string]any{"message": message, "state": json.RawMessage(b.snapshot())})
	}
	post := func(path string, f func(input) (string, error)) {
		mux.HandleFunc("POST "+path, func(w http.ResponseWriter, r *http.Request) {
			var in input
			if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&in); err != nil {
				reply(w, http.StatusBadRequest, "The request body must be JSON")
				return
			}
			msg, err := f(in)
			var d *Denial
			switch {
			case errors.As(err, &d):
				reply(w, http.StatusForbidden, d.Error())
			case errors.Is(err, errUnknown):
				reply(w, http.StatusNotFound, err.Error())
			case err != nil:
				log.Print(err)
				reply(w, http.StatusInternalServerError, "Something failed on the server")
			default:
				reply(w, http.StatusOK, msg)
			}
		})
	}
	post("/api/request", func(in input) (string, error) {
		l, err := b.Request(in.Engineer, in.Resource, in.Reason, in.Minutes)
		if err != nil {
			return "", err
		}
		if res, _ := findResource(in.Resource); res.Approval {
			return l.ID + " is waiting for a second person", nil
		}
		return l.ID + " issued at once, no ticket", nil
	})
	post("/api/approve", func(in input) (string, error) {
		return in.Lease + " approved and issued", b.Approve(in.Lease, in.Approver)
	})
	post("/api/use", func(in input) (string, error) { return b.Use(in.Lease) })
	post("/api/revoke", func(in input) (string, error) { return in.Lease + " revoked", b.Revoke(in.Lease) })
	post("/api/migrate", func(in input) (string, error) { return in.Service + " updated", b.Step(in.Service, in.Action) })
	post("/api/skip", func(input) (string, error) {
		b.Skip(61 * time.Minute)
		return "Clock moved forward 61 minutes", nil
	})
	post("/api/reset", func(input) (string, error) {
		b.Reset()
		return "Demo reset", nil
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write(b.snapshot())
	})
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"ok"}`))
	})
	files, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(NewBroker(time.Now)), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
