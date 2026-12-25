FROM golang:1.25-bookworm AS checker
WORKDIR /build
COPY go.mod go.sum ./
RUN go mod download
COPY internal/ internal/
COPY samples/ samples/
COPY cmd/ cmd/
RUN mkdir out && go run ./cmd/prerender > out/first.json \
 && GOOS=js GOARCH=wasm go build -trimpath -ldflags="-s -w" -o out/checker.wasm ./cmd/wasm && gzip -9 out/checker.wasm \
 && cp "$(go env GOROOT)/lib/wasm/wasm_exec.js" out/

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY --from=checker /build/out/ /app/src/graderaudit/web/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "graderaudit.main:app", "--host", "0.0.0.0", "--port", "8080"]
