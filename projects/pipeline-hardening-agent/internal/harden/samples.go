package harden

import (
	"context"
	"sort"
)

type Sample struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Text  string `json:"text"`
}

const triage = `name: triage
on:
  issues:
    types: [opened]
jobs:
  triage:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Log the issue
        run: echo "New issue ${{ github.event.issue.title }}"
      - name: Ask the agent
        uses: example/coding-agent@v1
        with:
          prompt: |
            Label this issue and suggest an owner.
            ${{ github.event.issue.body }}
`

const release = `name: release
on:
  push:
    tags: ["v*"]
permissions: write-all
jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
      - name: Install tool
        run: curl -sSL https://tools.example.com/install.sh | sh
      - uses: docker/login-action@v3
      - name: Notes
        run: ./notes.sh "${{ github.event.head_commit.message }}"
`

const dockerfile = `FROM golang:latest
WORKDIR /app
COPY . .
RUN go build -o server ./cmd/server
EXPOSE 8080
CMD ["./server", "--port=8080"]
`

var Samples = []Sample{
	{"triage", "Issue triage workflow with an AI agent", triage},
	{"release", "Release workflow", release},
	{"dockerfile", "Service Dockerfile", dockerfile},
}

type Repo struct {
	Name     string   `json:"repo"`
	Weekly   int      `json:"runs_per_week"`
	Risk     int      `json:"risk"`
	Findings int      `json:"findings"`
	Auto     int      `json:"auto"`
	Human    []string `json:"needs_person"`
	Wave     int      `json:"wave"`
}

var weight = map[string]int{"critical": 10, "high": 5, "medium": 2}

// Fleet scans a synthetic organisation and orders the rollout. Wave 1 is what the agent can finish alone.
func Fleet() []Repo {
	repos := []struct {
		name   string
		weekly int
		files  []string
	}{
		{"payments-api", 210, []string{release, dockerfile}},
		{"support-bot", 95, []string{triage, dockerfile}},
		{"web-frontend", 340, []string{triage}},
		{"billing-jobs", 60, []string{release}},
		{"docs-site", 25, []string{"on: push\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/cache@v4\n"}},
		{"auth-service", 180, []string{dockerfile}},
	}
	out := []Repo{}
	for _, in := range repos {
		r := Repo{Name: in.name, Weekly: in.weekly, Human: []string{}}
		for _, f := range in.files {
			res, err := Harden(context.Background(), nil, f, "")
			if err != nil {
				continue
			}
			for _, x := range res.Before {
				r.Findings++
				r.Risk += weight[x.Severity]
			}
			for _, x := range res.After {
				r.Human = append(r.Human, x.Rule)
				r.Auto--
			}
			r.Auto += len(res.Before)
		}
		r.Wave = 2
		if len(r.Human) == 0 {
			r.Wave = 1
		}
		out = append(out, r)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].Wave != out[j].Wave {
			return out[i].Wave < out[j].Wave
		}
		return out[i].Risk*out[i].Weekly > out[j].Risk*out[j].Weekly
	})
	return out
}
