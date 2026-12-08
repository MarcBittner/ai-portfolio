FROM --platform=$BUILDPLATFORM node:20-slim AS ui
WORKDIR /ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ui/ ./
RUN mkdir -p /out && npx tsc --noEmit \
 && npx esbuild src/main.tsx --bundle --minify --target=es2020 --outfile=/out/app.js

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY --from=ui /out/app.js /app/src/gpu_console/static/app.js
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn gpu_console.api:app --host 0.0.0.0 --port ${PORT}"]
