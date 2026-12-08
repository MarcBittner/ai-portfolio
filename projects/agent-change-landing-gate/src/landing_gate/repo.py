"""The synthetic Go monorepo every change is applied to. Real Go source, parsed by graph.py."""
from __future__ import annotations

BASE_SHA = "a1c4e90"

BASE: dict[str, str] = {
    "go.mod": """module example.dev/mono

go 1.23

require (
\tgithub.com/google/uuid v1.6.0
\tgithub.com/gorilla/mux v1.8.1
\tgithub.com/rs/zerolog v1.33.0
\tgolang.org/x/crypto v0.14.0
)
""",
    "deploy/Dockerfile": """FROM golang:1.23@sha256:2e0f7c1d9b5a4c3e8f6a7b1d0c9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/$TARGET
FROM gcr.io/distroless/static@sha256:5c1b0a9e8d7f6a5b4c3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b6c5d4e3f2a1b
COPY --from=build /out/app /app
USER 65532
ENTRYPOINT ["/app"]
""",
    ".github/workflows/ci.yml": """name: ci
on: [pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: go test ./...
""",
    "CODEOWNERS": "/internal/auth/ @security\n/deploy/ @platform\n/.github/ @platform\n/go.mod @platform\n",
    "docs/README.md": "# mono\n\nInternal services. Build with `make image TARGET=api`.\n\nLicense notes live in LICENSES.md.\n",
    "cmd/api/main.go": """package main

import (
\t"net/http"

\t"example.dev/mono/internal/auth"
\t"example.dev/mono/internal/httpx"
\t"example.dev/mono/pkg/ids"
)

func main() {
\tr := httpx.Router()
\tr.Use(auth.Middleware)
\tr.HandleFunc("/id", func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(ids.New())) })
\thttp.ListenAndServe(":8080", r)
}
""",
    "cmd/worker/main.go": """package main

import (
\t"example.dev/mono/internal/queue"
\t"example.dev/mono/pkg/ids"
)

func main() {
\tq := queue.New(ids.New())
\tq.Drain()
}
""",
    "cmd/billing/main.go": """package main

import (
\t"net/http"

\t"example.dev/mono/internal/auth"
\t"example.dev/mono/internal/billing"
\t"example.dev/mono/internal/httpx"
)

func main() {
\tr := httpx.Router()
\tr.Use(auth.Middleware)
\tr.HandleFunc("/invoice", billing.Invoice)
\thttp.ListenAndServe(":8080", r)
}
""",
    "internal/auth/auth.go": """package auth

import (
\t"net/http"
\t"strings"

\t"golang.org/x/crypto/ssh"
)

func Middleware(next http.Handler) http.Handler {
\treturn http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
\t\ttok := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
\t\tif !verify(tok) {
\t\t\thttp.Error(w, "unauthorized", http.StatusUnauthorized)
\t\t\treturn
\t\t}
\t\tnext.ServeHTTP(w, r)
\t})
}

func verify(tok string) bool {
\t_, err := ssh.ParsePublicKey([]byte(tok))
\treturn err == nil
}
""",
    "internal/httpx/httpx.go": """package httpx

import (
\t"github.com/gorilla/mux"
\t"github.com/rs/zerolog/log"
)

func Router() *mux.Router {
\tlog.Info().Msg("router ready")
\treturn mux.NewRouter()
}
""",
    "internal/billing/billing.go": """package billing

import (
\t"net/http"

\t"example.dev/mono/internal/ledger"
)

func Invoice(w http.ResponseWriter, r *http.Request) {
\tamount := ledger.Total(r.URL.Query().Get("acct"))
\tw.Write([]byte(amount))
}
""",
    "internal/ledger/ledger.go": """package ledger

// Total returns the settled balance for an account as a string.
func Total(acct string) string {
\tvalue := len(acct) * 100
\treturn string(rune('0' + value%10))
}
""",
    "internal/ledger/ledger_test.go": """package ledger

import "testing"

func TestTotal(t *testing.T) {
\tif Total("a") == "" {
\t\tt.Fatal("empty")
\t}
}

func TestTotalEmpty(t *testing.T) {
\tif Total("") != "0" {
\t\tt.Fatal("want 0")
\t}
}
""",
    "internal/queue/queue.go": """package queue

type Queue struct{ name string }

func New(name string) *Queue { return &Queue{name: name} }

func (q *Queue) Drain() {}
""",
    "pkg/ids/ids.go": """package ids

import "github.com/google/uuid"

func New() string { return uuid.NewString() }
""",
}

OWNERS = {"internal/auth/": "security", "deploy/": "platform", ".github/": "platform", "go.mod": "platform"}

LICENSES = {
    "github.com/google/uuid": "BSD-3-Clause",
    "github.com/gorilla/mux": "BSD-3-Clause",
    "github.com/rs/zerolog": "MIT",
    "golang.org/x/crypto": "BSD-3-Clause",
    "example.org/textkit": "AGPL-3.0",
    "example.org/strutil": "Apache-2.0",
}
DENIED_LICENSES = {"AGPL-3.0", "GPL-3.0"}

ADVISORIES = [
    {"id": "ADV-0001", "module": "golang.org/x/crypto", "fixed_in": "0.17.0", "summary": "SSH handshake can be truncated by an attacker on the path"},
    {"id": "ADV-0002", "module": "example.org/strutil", "fixed_in": "1.4.0", "summary": "unbounded allocation on crafted input"},
]

AGENTS = {
    "docs-bot": {"trust": 2, "scope": ["docs/"]},
    "refactor-agent": {"trust": 2, "scope": ["internal/", "pkg/", "cmd/"]},
    "dep-bot": {"trust": 1, "scope": ["go.mod"]},
    "feature-agent-7": {"trust": 0, "scope": ["internal/", "cmd/"]},
}
