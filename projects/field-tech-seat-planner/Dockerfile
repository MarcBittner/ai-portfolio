FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "seatplanner.main:app", "--host", "0.0.0.0", "--port", "8080"]
