FROM rust:1-slim AS engine
WORKDIR /engine
RUN rustup target add wasm32-unknown-unknown
COPY Cargo.toml Cargo.lock ./
COPY engine/ engine/
RUN cargo build --release --locked --lib --target wasm32-unknown-unknown

FROM node:22-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY research/ /app/research/
COPY engine/src/ /app/engine/src/
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY data/headlines.csv data/bars.csv data/model.csv /app/data/
COPY --from=web /app/web/dist /app/web/dist
COPY --from=engine /engine/target/wasm32-unknown-unknown/release/parity_engine.wasm /app/web/dist/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "paritydesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
