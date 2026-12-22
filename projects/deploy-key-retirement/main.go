package main

import (
	"crypto/rand"
	"crypto/rsa"
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

//go:embed static
var static embed.FS

type progress struct {
	window   int
	wildcard bool
	planned  bool
	replay   []Replayed
	attacks  []Attack
	retired  bool
}

type Replayed struct {
	Call
	Allowed bool `json:"allowed"`
}

type Attack struct {
	Name    string `json:"name"`
	Subject string `json:"subject"`
	Got     bool   `json:"gotIn"`
	Reason  string `json:"reason"`
}

type app struct {
	mu       sync.Mutex
	sessions map[string]map[string]*progress
	key      *rsa.PrivateKey
}

func newApp() *app {
	k, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		log.Fatal(err)
	}
	return &app{sessions: map[string]map[string]*progress{}, key: k}
}

func (a *app) session(id string) map[string]*progress {
	s, ok := a.sessions[id]
	if !ok {
		if len(a.sessions) >= 500 {
			clear(a.sessions)
		}
		s = map[string]*progress{}
		for _, p := range pipelines {
			s[p.ID] = &progress{window: 30}
		}
		a.sessions[id] = s
	}
	return s
}

func (a *app) token(sub, aud string, issued time.Time) string {
	return sign(a.key, Claims{Iss: issuer, Aud: aud, Sub: sub, Iat: issued.Unix(), Exp: issued.Add(5 * time.Minute).Unix()})
}

func (a *app) replay(p *Pipeline, st *progress) (string, []Replayed) {
	now := time.Now()
	t := trustFor(p, st.wildcard)
	c, err := exchange(&a.key.PublicKey, t, a.token(trustFor(p, false).Sub, t.Aud, now), now)
	if err != nil {
		return err.Error(), nil
	}
	policy := leastPrivilege(p, st.window)
	var out []Replayed
	for _, call := range p.Calls {
		out = append(out, Replayed{call, allowed(policy, call.Action, call.Resource)})
	}
	for _, s := range p.Secrets {
		r := strings.Replace(secretRef(p, s.Name), "*", "Xk3f9q", 1)
		act := readSecret(p.Cloud)
		out = append(out, Replayed{Call{Action: act, Resource: r}, allowed(policy, act, r)})
	}
	return c.Sub, out
}

func (a *app) attack(p *Pipeline, st *progress) []Attack {
	now := time.Now()
	t := trustFor(p, st.wildcard)
	own := trustFor(p, false).Sub
	try := func(name, sub, token string) Attack {
		_, err := exchange(&a.key.PublicKey, t, token, now)
		if err != nil {
			return Attack{name, sub, false, err.Error()}
		}
		return Attack{name, sub, true, "the token service issued a credential"}
	}
	var out []Attack
	for _, x := range []struct{ name, sub string }{
		{"Pull request that nobody merged", "repo:" + p.Repo + ":pull_request"},
		{"Unreviewed feature branch", "repo:" + p.Repo + ":ref:refs/heads/try-something"},
		{"Another team's repository", "repo:" + org + "/marketing-site:environment:" + p.Env},
	} {
		out = append(out, try(x.name, x.sub, a.token(x.sub, t.Aud, now)))
	}
	out = append(out, try("Token copied from a log an hour later", own, a.token(own, t.Aud, now.Add(-time.Hour))))
	forged := a.token(sandboxSub, t.Aud, now)
	body, _ := json.Marshal(Claims{Iss: issuer, Aud: t.Aud, Sub: own, Iat: now.Unix(), Exp: now.Add(5 * time.Minute).Unix()})
	part := strings.Split(forged, ".")
	out = append(out, try("Token edited to claim production", own, part[0]+"."+b64.EncodeToString(body)+"."+part[2]))
	action, resource := "iam:CreateUser", "arn:aws:iam::"+account+":user/backdoor"
	if p.Cloud == "GCP" {
		action, resource = "iam.serviceAccountKeys.create", "projects/"+gcpProject+"/serviceAccounts/backdoor"
	}
	ok := allowed(leastPrivilege(p, st.window), action, resource)
	reason := "the role has no statement for " + action
	if ok {
		reason = "the role allows " + action
	}
	return append(out, Attack{"Stolen job tries to create a new login", action, ok, reason})
}

const sandboxSub = "repo:" + org + "/sandbox:pull_request"

// blockers lists why the old key may not be deleted yet.
func blockers(st *progress) []string {
	b := []string{}
	if !st.planned {
		return []string{"No role has been written yet."}
	}
	if st.replay == nil {
		b = append(b, "The new role has not been run against the recorded calls.")
	}
	for _, r := range st.replay {
		if !r.Allowed {
			b = append(b, "The new role would break the job: "+r.Action+" was last used "+strconv.Itoa(r.LastDays)+" days ago.")
		}
	}
	if st.attacks == nil {
		b = append(b, "Break-in attempts have not been run.")
	}
	for _, x := range st.attacks {
		if x.Got {
			b = append(b, x.Name+" gets in.")
		}
	}
	return b
}

type view struct {
	Pipeline
	Window    int         `json:"window"`
	Wildcard  bool        `json:"wildcard"`
	Retired   bool        `json:"retired"`
	Policy    []Statement `json:"policy,omitempty"`
	Terraform string      `json:"terraform,omitempty"`
	Workflow  string      `json:"workflow,omitempty"`
	Replay    []Replayed  `json:"replay,omitempty"`
	Attacks   []Attack    `json:"attacks,omitempty"`
	Blockers  []string    `json:"blockers"`
	Message   string      `json:"message,omitempty"`
}

type state struct {
	Pipelines []view `json:"pipelines"`
}

type request struct {
	Pipeline string `json:"pipeline"`
	Action   string `json:"action"`
	Window   int    `json:"window"`
	Wildcard bool   `json:"wildcard"`
}

func (a *app) act(id string, q request) (state, bool) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if q.Action == "reset" {
		delete(a.sessions, id)
	}
	s := a.session(id)
	msg := ""
	if q.Action != "" && q.Action != "reset" {
		p := find(q.Pipeline)
		if p == nil {
			return state{}, false
		}
		st := s[p.ID]
		switch q.Action {
		case "plan":
			if st.retired {
				break
			}
			if q.Window != 7 && q.Window != 30 && q.Window != 90 {
				return state{}, false
			}
			*st = progress{window: q.Window, wildcard: q.Wildcard, planned: true}
		case "replay":
			if st.planned {
				_, st.replay = a.replay(p, st)
			}
		case "attack":
			if st.planned {
				st.attacks = a.attack(p, st)
			}
		case "retire":
			if len(blockers(st)) == 0 {
				st.retired = true
			}
		case "oldkey":
			if st.retired {
				msg = "Refused: InvalidClientTokenId. The key no longer exists."
				if p.Cloud == "GCP" {
					msg = "Refused: invalid_grant. The key no longer exists."
				}
			} else {
				msg = "Accepted from any laptop, " + strconv.Itoa(p.Key.AgeDays) + " days after it was made. It can do this: " + p.Grant + "."
			}
		default:
			return state{}, false
		}
	}
	var out state
	for i := range pipelines {
		p := &pipelines[i]
		st := s[p.ID]
		v := view{Pipeline: *p, Window: st.window, Wildcard: st.wildcard, Retired: st.retired, Replay: st.replay, Attacks: st.attacks, Blockers: blockers(st)}
		if st.planned {
			t := trustFor(p, st.wildcard)
			v.Policy = leastPrivilege(p, st.window)
			v.Terraform = terraform(p, t, v.Policy)
			v.Workflow = workflow(p)
		}
		if p.ID == q.Pipeline {
			v.Message = msg
		}
		out.Pipelines = append(out.Pipelines, v)
	}
	return out, true
}

func (a *app) handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte("ok")) })
	mux.HandleFunc("POST /api/act", func(w http.ResponseWriter, r *http.Request) {
		var q request
		id := r.Header.Get("X-Session")
		if len(id) > 64 || json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil {
			http.Error(w, "bad request", http.StatusBadRequest)
			return
		}
		s, ok := a.act(id, q)
		if !ok {
			http.Error(w, "unknown pipeline, action or window", http.StatusBadRequest)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(s)
	})
	web, err := fs.Sub(static, "static")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(web))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: newApp().handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
