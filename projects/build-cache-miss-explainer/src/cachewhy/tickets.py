"""Five invented support tickets: a customer's complaint, their Dockerfile and what the commit changed."""

NODE = """FROM node:22-slim
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
CMD ["node", "dist/server.js"]
"""

GO = """FROM golang:1.23 AS build
WORKDIR /src
ARG GIT_SHA
ENV COMMIT=$GIT_SHA
RUN apt-get update && apt-get install -y protobuf-compiler
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
RUN go build -ldflags "-X main.sha=$GIT_SHA" -o /out/api ./cmd/api

FROM gcr.io/distroless/base
COPY --from=build /out/api /api
ENTRYPOINT ["/api"]
"""

PY = """FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y libpq-dev
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
RUN python -m compileall -q . && pytest -q tests/smoke test
CMD ["python", "-m", "worker"]
"""

TICKETS = [
    {"id": "reinstall", "title": "Every one-line change reinstalls all our packages", "customer": "web platform team",
     "message": "I changed one string in a handler and the build spent minutes in npm again. Is your cache broken?",
     "dockerfile": NODE, "dockerignore": "node_modules\n.git\n", "changed": ["src/api/billing.ts"],
     "changed_args": [], "cold": False, "expect": "files"},
    {"id": "sha", "title": "Slow since we stamped the commit SHA into the binary", "customer": "API team",
     "message": "Since last week every build redoes apt-get and downloads all Go modules. Nothing else changed.",
     "dockerfile": GO, "dockerignore": ".git\n", "changed": ["cmd/api/main.go"], "changed_args": ["GIT_SHA"],
     "cold": False, "expect": "arg"},
    {"id": "docs", "title": "A README typo triggers the full test step", "customer": "data team",
     "message": "I fixed a typo in the docs and the pipeline recompiled and re-tested everything. Why?",
     "dockerfile": PY, "dockerignore": "", "changed": ["README.md", "docs/setup.md", ".git/index"],
     "changed_args": [], "cold": False, "expect": "files"},
    {"id": "cold", "title": "Seconds on my laptop, minutes in CI, every time", "customer": "mobile backend team",
     "message": "Locally almost everything says CACHED. In CI nothing ever does.",
     "dockerfile": PY, "dockerignore": ".git\n", "changed": ["worker/jobs.py"], "changed_args": [], "cold": True,
     "expect": "cold"},
    {"id": "bump", "title": "Dependency bump took a long time (is that a bug?)", "customer": "payments team",
     "message": "We upgraded one library and the install ran again. Can the cache avoid that?",
     "dockerfile": PY, "dockerignore": ".git\n", "changed": ["requirements.txt"], "changed_args": [], "cold": False,
     "expect": "files"},
]
BY_ID = {t["id"]: t for t in TICKETS}
