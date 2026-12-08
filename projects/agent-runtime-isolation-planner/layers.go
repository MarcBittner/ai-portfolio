package main

import (
	"fmt"
	"math"
	"regexp"
	"strings"
)

type Layer struct {
	Idx   int     `json:"idx"`
	Instr string  `json:"instr"`
	Cmd   string  `json:"cmd"`
	MB    float64 `json:"mb"`
	Kind  string  `json:"kind"` // base, deps, code, other
}

var baseMB = map[string]float64{
	"python:3.11-slim": 48, "python:3.12-slim": 50, "python:3.11": 360, "node:20-slim": 75, "node:20-alpine": 55,
	"golang:1.23-alpine": 120, "ubuntu:24.04": 30, "debian:12-slim": 30, "gcr.io/distroless/static": 3,
	"nvidia/cuda:12.4.1-runtime-ubuntu22.04": 1400, "alpine:3.20": 8,
}

var pkgMB = map[string]float64{
	"torch": 780, "torchaudio": 20, "transformers": 45, "numpy": 18, "onnxruntime": 14, "faster-whisper": 12,
	"livekit-agents": 14, "livekit-plugins-openai": 4, "livekit-plugins-silero": 28, "livekit-plugins-deepgram": 3,
	"openai": 5, "requests": 1, "httpx": 2, "pydantic": 6, "playwright": 40, "scapy": 3, "pandas": 55, "langchain": 25,
}

var (
	pipPkg = regexp.MustCompile(`^[A-Za-z0-9_.\-]+`)
)

func ParseDockerfile(df string) []Layer {
	var layers []Layer
	var cur string
	flush := func() {
		cur = strings.TrimSpace(cur)
		if cur == "" {
			return
		}
		layers = append(layers, buildLayer(len(layers), cur))
		cur = ""
	}
	for _, line := range strings.Split(df, "\n") {
		t := strings.TrimSpace(line)
		if t == "" || strings.HasPrefix(t, "#") {
			continue
		}
		cont := strings.HasSuffix(t, "\\")
		cur += " " + strings.TrimSuffix(t, "\\")
		if !cont {
			flush()
		}
	}
	flush()
	out := layers[:0]
	for _, l := range layers {
		switch l.Instr {
		case "FROM", "RUN", "COPY", "ADD":
			l.Idx = len(out)
			out = append(out, l)
		}
	}
	return out
}

func buildLayer(i int, s string) Layer {
	parts := strings.SplitN(s, " ", 2)
	instr := strings.ToUpper(parts[0])
	cmd := ""
	if len(parts) > 1 {
		cmd = strings.TrimSpace(parts[1])
	}
	l := Layer{Idx: i, Instr: instr, Cmd: cmd, Kind: "other", MB: 1}
	switch instr {
	case "FROM":
		img := strings.Fields(cmd)[0]
		l.Kind = "base"
		if mb, ok := baseMB[img]; ok {
			l.MB = mb
		} else {
			l.MB = 150
		}
	case "COPY", "ADD":
		f := strings.Fields(cmd)
		src := ""
		if len(f) >= 2 {
			src = f[len(f)-2]
		}
		if strings.HasPrefix(f[0], "--") && len(f) >= 3 {
			src = f[len(f)-2]
		}
		if src == "requirements.txt" || src == "package.json" || src == "go.mod" || src == "go.sum" || src == "package-lock.json" {
			l.MB, l.Kind = 0.05, "manifest"
		} else {
			l.MB, l.Kind = 8, "code"
		}
	case "RUN":
		l.MB, l.Kind = runMB(cmd)
	}
	return l
}

func runMB(cmd string) (float64, string) {
	switch {
	case strings.Contains(cmd, "pip install") || strings.Contains(cmd, "pip3 install"):
		after := cmd[strings.Index(cmd, "install")+7:]
		mb, n := 0.0, 0
		if strings.Contains(after, "-r ") {
			return 180, "deps"
		}
		for _, tok := range strings.Fields(after) {
			if strings.HasPrefix(tok, "-") {
				continue
			}
			name := strings.ToLower(pipPkg.FindString(tok))
			if name == "" {
				continue
			}
			n++
			if m, ok := pkgMB[name]; ok {
				mb += m
			} else {
				mb += 12
			}
		}
		return math.Max(mb, 5), "deps"
	case strings.Contains(cmd, "npm ci") || strings.Contains(cmd, "npm install") || strings.Contains(cmd, "yarn install"):
		return 140, "deps"
	case strings.Contains(cmd, "apt-get install") || strings.Contains(cmd, "apk add"):
		n := len(strings.Fields(cmd[strings.Index(cmd, "install")+len("install"):]))
		return 30 + 22*float64(n), "deps"
	case strings.Contains(cmd, "go build"):
		return 24, "code"
	case strings.Contains(cmd, "playwright install"):
		return 420, "deps"
	}
	return 2, "other"
}

type Reorder struct {
	Needed        bool     `json:"needed"`
	Why           string   `json:"why"`
	ChurnMBBefore float64  `json:"churn_mb_before"`
	ChurnMBAfter  float64  `json:"churn_mb_after"`
	Suggested     []string `json:"suggested"`
}

// Every layer from the first changed layer onward is re-pulled after a code change.
func CheckOrder(layers []Layer) Reorder {
	firstCode, lastDeps := -1, -1
	for _, l := range layers {
		if l.Kind == "code" && firstCode < 0 {
			firstCode = l.Idx
		}
		if l.Kind == "deps" {
			lastDeps = l.Idx
		}
	}
	r := Reorder{}
	churn := func(from int) float64 {
		s := 0.0
		for _, l := range layers {
			if l.Idx >= from {
				s += l.MB
			}
		}
		return s
	}
	if firstCode < 0 {
		return r
	}
	r.ChurnMBBefore = churn(firstCode)
	codeMB := 0.0
	for _, l := range layers {
		if l.Kind == "code" {
			codeMB += l.MB
		}
	}
	r.ChurnMBAfter = codeMB
	if lastDeps > firstCode {
		r.Needed = true
		r.Why = fmt.Sprintf("a code COPY (layer %d) comes before the dependency install (layer %d), so every code change re-pulls %.0f MB of dependencies", firstCode, lastDeps, r.ChurnMBBefore-codeMB)
		r.Suggested = []string{"COPY the dependency manifest alone", "RUN the dependency install", "COPY the source last"}
	} else {
		r.ChurnMBBefore = codeMB
	}
	return r
}

func totalMB(layers []Layer) (total, deps float64) {
	for _, l := range layers {
		total += l.MB
		if l.Kind == "deps" {
			deps += l.MB
		}
	}
	return
}

func baseImage(layers []Layer) string {
	if len(layers) > 0 && layers[0].Instr == "FROM" {
		return strings.Fields(layers[0].Cmd)[0]
	}
	return "unknown"
}
