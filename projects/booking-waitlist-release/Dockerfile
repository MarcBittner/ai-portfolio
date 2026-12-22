FROM node:20-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<6" "gunicorn>=23" "whitenoise>=6.7"
COPY src/ /app/src/
COPY --from=web /app/src/booking/static /app/src/booking/static
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "python -m booking.prepare && exec gunicorn booking.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 4"]
