// Package sample writes two invented execution logs of one repository: last week's good
// CI build and Monday's slow one. Same input, same bytes.
package sample

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"strconv"
	"strings"
	"time"
)

type kv struct {
	Name  string `json:"name"`
	Value string `json:"value"`
}

type digest struct {
	Hash      string `json:"hash"`
	SizeBytes string `json:"sizeBytes"`
}

type file struct {
	Path   string `json:"path"`
	Digest digest `json:"digest"`
}

type metrics struct {
	Total      string `json:"totalTime"`
	Fetch      string `json:"fetchTime,omitempty"`
	Queue      string `json:"queueTime,omitempty"`
	Upload     string `json:"uploadTime,omitempty"`
	Exec       string `json:"executionWallTime,omitempty"`
	InputBytes string `json:"inputBytes"`
	Start      string `json:"startTime"`
}

type spawn struct {
	CommandArgs []string `json:"commandArgs"`
	Env         []kv     `json:"environmentVariables"`
	Platform    struct {
		Properties []kv `json:"properties"`
	} `json:"platform"`
	Inputs          []file   `json:"inputs"`
	ListedOutputs   []string `json:"listedOutputs"`
	Cacheable       bool     `json:"cacheable"`
	RemoteCacheable bool     `json:"remoteCacheable"`
	Mnemonic        string   `json:"mnemonic"`
	ActualOutputs   []file   `json:"actualOutputs"`
	Runner          string   `json:"runner"`
	CacheHit        bool     `json:"cacheHit"`
	TargetLabel     string   `json:"targetLabel"`
	Digest          digest   `json:"digest"`
	Host            string   `json:"executorHostname,omitempty"`
	Metrics         metrics  `json:"metrics"`
}

const bin = "bazel-out/k8-opt/bin/"

type action struct {
	label, mnemonic, out string
	srcs                 []string // source files
	deps                 []*action
	exec                 float64
	cpp, uncached        bool
	// What happens to it on Monday.
	edited, lost bool
	host         string
}

type repo struct{ all []*action }

func (r *repo) add(a action) *action {
	p := &a
	r.all = append(r.all, p)
	return p
}

// jitter spreads values without a random generator.
func jitter(s string, lo, hi float64) float64 {
	h := sha256.Sum256([]byte(s))
	return lo + (hi-lo)*float64(int(h[0])<<8|int(h[1]))/65535
}

func layout() *repo {
	r := &repo{}
	host := func(i int) string {
		return []string{"executor-2a9", "executor-4c1", "executor-7f3", "executor-b05"}[i%4]
	}

	// A schema compiler written in Go, whose cached binary goes missing on Monday.
	var toolLibs []*action
	for i := range 6 {
		toolLibs = append(toolLibs, r.add(action{label: fmt.Sprintf("//tools/schema/pkg%d:go_default_library", i), mnemonic: "GoCompilePkg",
			out: fmt.Sprintf("tools/schema/pkg%d.a", i), srcs: []string{fmt.Sprintf("tools/schema/pkg%d/parse.go", i)}, exec: 6 + float64(i), lost: true}))
	}
	tool := r.add(action{label: "//tools/schema:compiler", mnemonic: "GoLink", out: "tools/schema/compiler",
		deps: toolLibs, exec: 38, lost: true})
	headers := r.add(action{label: "//storage/schema:headers", mnemonic: "Genrule", out: "storage/schema/tables.h",
		srcs: []string{"storage/schema/tables.sch"}, deps: []*action{tool}, exec: 9, cpp: true})

	// The C++ storage engine: six layers, each needing the one below.
	below := []*action{headers}
	for layer := range 6 {
		var objs []*action
		for i := range 22 {
			name := fmt.Sprintf("storage/engine/l%d/unit%02d", layer, i)
			objs = append(objs, r.add(action{label: "//storage/engine:l" + strconv.Itoa(layer), mnemonic: "CppCompile",
				out: name + ".o", srcs: []string{name + ".cc"}, deps: below, exec: jitter(name, 8, 24), cpp: true}))
		}
		lib := r.add(action{label: "//storage/engine:l" + strconv.Itoa(layer), mnemonic: "CppArchive",
			out: fmt.Sprintf("storage/engine/libl%d.a", layer), deps: objs, exec: 4, cpp: true})
		below = []*action{lib}
	}
	server := r.add(action{label: "//storage/server:server", mnemonic: "CppLink", out: "storage/server/server",
		srcs: []string{"storage/server/main.o"}, deps: below, exec: 34, cpp: true})

	// Go services that do not touch the engine.
	for s, name := range []string{"accounts", "billing", "catalog", "search", "gateway", "notify", "ledger", "reports"} {
		var libs []*action
		for i := range 24 {
			p := fmt.Sprintf("services/%s/internal/p%02d", name, i)
			a := action{label: "//" + p + ":go_default_library", mnemonic: "GoCompilePkg", out: p + ".a",
				srcs: []string{p + "/code.go"}, exec: jitter(p, 2, 9)}
			if i > 0 && i%6 != 0 {
				a.deps = []*action{libs[i-1]}
			}
			libs = append(libs, r.add(a))
		}
		link := r.add(action{label: "//services/" + name + ":" + name, mnemonic: "GoLink", out: "services/" + name + "/" + name,
			deps: libs, exec: jitter(name, 12, 20)})
		r.add(action{label: "//services/" + name + ":" + name + "_test", mnemonic: "TestRunner",
			out: "services/" + name + "/test.log", deps: []*action{link}, exec: jitter(name+"t", 20, 40), host: host(s)})
	}

	// One real edit: a message definition that billing is built from.
	proto := r.add(action{label: "//proto/invoice:invoice_go_proto", mnemonic: "GoProtocGen", out: "proto/invoice/invoice.pb.go",
		srcs: []string{"proto/invoice/invoice.proto"}, exec: 7, edited: true})
	plib := r.add(action{label: "//proto/invoice:invoice_go_proto", mnemonic: "GoCompilePkg", out: "proto/invoice/invoice.a",
		deps: []*action{proto}, exec: 8})
	prev := plib
	for i := range 4 {
		p := fmt.Sprintf("services/invoicing/p%d", i)
		prev = r.add(action{label: "//" + p + ":go_default_library", mnemonic: "GoCompilePkg", out: p + ".a",
			srcs: []string{p + "/code.go"}, deps: []*action{prev}, exec: 11})
	}
	il := r.add(action{label: "//services/invoicing:invoicing", mnemonic: "GoLink", out: "services/invoicing/invoicing", deps: []*action{prev}, exec: 18})
	r.add(action{label: "//services/invoicing:invoicing_test", mnemonic: "TestRunner", out: "services/invoicing/test.log",
		deps: []*action{il}, exec: 46, host: "executor-4c1"})

	// Integration tests tagged no-cache: they run every time, on unchanged inputs, so they
	// show how fast each worker is.
	for i := range 16 {
		name := fmt.Sprintf("//integration:suite_%02d", i)
		r.add(action{label: name, mnemonic: "TestRunner", out: fmt.Sprintf("integration/suite_%02d/test.log", i),
			srcs: []string{fmt.Sprintf("integration/suite_%02d.sh", i)}, exec: jitter(name, 25, 70), uncached: true, host: host(i)})
	}
	r.add(action{label: "//storage/server:e2e_test", mnemonic: "TestRunner", out: "storage/server/e2e/test.log",
		srcs: []string{"storage/server/e2e.sh"}, deps: []*action{server}, exec: 142, uncached: true, host: "executor-7f3"})
	return r
}

func hash(parts ...string) string {
	h := sha256.Sum256([]byte(strings.Join(parts, "\x00")))
	return hex.EncodeToString(h[:])
}

func secs(f float64) string { return strconv.FormatFloat(math.Round(f*1000)/1000, 'f', 3, 64) + "s" }

func build(monday bool) []byte {
	r := layout()
	outHash := map[*action]string{}
	end := map[*action]float64{}
	day := time.Date(2030, 3, 7, 6, 12, 0, 0, time.UTC)
	if monday {
		day = time.Date(2030, 3, 11, 6, 40, 0, 0, time.UTC)
	}
	var out bytes.Buffer
	enc := json.NewEncoder(&out)
	enc.SetIndent("", "  ")
	enc.SetEscapeHTML(false)
	for n, a := range r.all {
		s := spawn{Mnemonic: a.mnemonic, TargetLabel: a.label, Cacheable: !a.uncached, RemoteCacheable: !a.uncached,
			ListedOutputs: []string{bin + a.out}}
		s.CommandArgs = []string{map[string]string{"CppCompile": "external/cc_toolchain/bin/clang", "CppArchive": "external/cc_toolchain/bin/llvm-ar",
			"CppLink": "external/cc_toolchain/bin/clang", "GoCompilePkg": "external/go_sdk/builder", "GoLink": "external/go_sdk/builder",
			"GoProtocGen": "external/protoc/protoc", "Genrule": bin + "tools/schema/compiler", "TestRunner": "external/bazel_tools/tools/test/test-setup.sh"}[a.mnemonic],
			"-o", bin + a.out}
		path := "/usr/local/bin:/usr/bin:/bin"
		if monday && a.cpp {
			path = "/opt/ci-image/2030.10/bin:/usr/local/bin:/usr/bin:/bin"
		}
		s.Env = []kv{{"PATH", "/usr/bin:/bin"}}
		if a.cpp {
			s.Env = []kv{{"PATH", path}}
		}
		s.Platform.Properties = []kv{{"Pool", "default"}, {"container-image", "docker://registry.invalid/ci@sha256:5d1c"}}
		contents := []string{}
		input := func(p, h string) {
			s.Inputs = append(s.Inputs, file{p, digest{h, "2048"}})
			contents = append(contents, h)
		}
		for _, src := range a.srcs {
			v := "v1"
			if monday && a.edited {
				v = "v2"
			}
			input(src, hash(src, v))
		}
		for _, d := range a.deps {
			input(bin+d.out, outHash[d])
		}
		// Outputs depend on file contents, not on PATH, as with a hermetic toolchain.
		outHash[a] = hash(append([]string{a.out}, contents...)...)
		key := hash(append(append([]string{s.Env[0].Value}, s.CommandArgs...), contents...)...)
		s.Digest = digest{key, "142"}
		s.ActualOutputs = []file{{bin + a.out, digest{outHash[a], "4096"}}}

		changed := false
		for _, d := range a.deps {
			changed = changed || d.edited
		}
		if monday && changed {
			a.edited = true
		}
		runs := a.uncached || (monday && (a.cpp || a.lost || a.edited))
		// Last week's run had a small edit of its own, so it executed something too.
		if !monday && (n%9 == 0 && !a.cpp && !a.lost && a.mnemonic == "GoCompilePkg") {
			runs = true
		}
		start := 0.0
		for _, d := range a.deps {
			start = max(start, end[d])
		}
		if start > 0 {
			start += 0.08
		}
		var total float64
		var m metrics
		if runs {
			exec := a.exec * jitter(a.out+strconv.FormatBool(monday), 0.97, 1.03)
			queue := jitter(a.out+"q"+strconv.FormatBool(monday), 0.1, 0.5)
			s.Host = a.host
			if s.Host == "" {
				s.Host = []string{"executor-2a9", "executor-4c1", "executor-b05"}[n%3]
			}
			if monday {
				// The default pool is short of executors from the start of the run.
				queue = jitter(a.out+"q2", 9, 19)
				if s.Host == "executor-7f3" {
					exec *= 2.3
				}
			}
			fetch, up := 0.4, 0.2
			total = queue + fetch + exec + up
			s.Runner = "remote"
			m = metrics{Queue: secs(queue), Fetch: secs(fetch), Upload: secs(up), Exec: secs(exec)}
		} else {
			total = jitter(a.out+"h", 0.05, 0.25)
			s.Runner, s.CacheHit = "remote cache hit", true
			m = metrics{Fetch: secs(total)}
		}
		end[a] = start + total
		m.Total, m.InputBytes = secs(total), strconv.Itoa(2048*len(s.Inputs))
		m.Start = day.Add(time.Duration(start * float64(time.Second))).Format("2006-01-02T15:04:05.000Z07:00")
		s.Metrics = m
		if err := enc.Encode(s); err != nil {
			panic(err)
		}
	}
	return out.Bytes()
}

// Baseline is last week's good run.
func Baseline() []byte { return build(false) }

// Slow is Monday's run.
func Slow() []byte { return build(true) }
