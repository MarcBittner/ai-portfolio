FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<6" "graphene-django>=3.2" "numpy>=1.26" "pandas>=2.2" "gunicorn>=22" "whitenoise>=6.6"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src DJANGO_SETTINGS_MODULE=cellfade.settings PORT=8080 WEB_DIST=/app/web/dist
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
