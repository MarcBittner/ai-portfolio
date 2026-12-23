FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
ENV PORT=8080
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn cutdesk.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
