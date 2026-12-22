FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
ENV PORT=8080
EXPOSE 8080
USER nobody
CMD ["sh", "-c", "uvicorn lakeclose.api:create_app --factory --host 0.0.0.0 --port ${PORT:-8080}"]
