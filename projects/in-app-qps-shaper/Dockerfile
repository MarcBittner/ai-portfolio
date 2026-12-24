FROM golang:1.25 AS core
WORKDIR /src
COPY go.mod ./
COPY rtb/ rtb/
COPY shaping/ shaping/
COPY desk/ desk/
COPY cmd/ cmd/
RUN mkdir /out && cp "$(go env GOROOT)/lib/wasm/wasm_exec.js" /out/ \
  && GOOS=js GOARCH=wasm go build -trimpath -ldflags="-s -w" -o /out/core.wasm ./cmd/wasm \
  && gzip -9 -k /out/core.wasm

FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY --from=core /out/ public/
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "qpsserver.main:app", "--host", "0.0.0.0", "--port", "8080"]
