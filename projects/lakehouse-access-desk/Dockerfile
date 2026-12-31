FROM python:3.11-slim
WORKDIR /app
COPY src/lakedesk lakedesk
COPY web/index.html lakedesk/index.html
ENV PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "lakedesk.server"]
