FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<6" "gunicorn>=25"
COPY src/ /app/src/
COPY --from=ui /ui/dist/app.js /app/src/heatquote/static/app.js
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "django-admin migrate --settings=heatquote.settings -v0 && exec gunicorn heatquote.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 8 --timeout 240 --worker-tmp-dir /tmp --no-control-socket"]
