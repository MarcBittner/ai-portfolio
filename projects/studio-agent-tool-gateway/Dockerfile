FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
COPY deploy/policies/ deploy/policies/
RUN pip install --no-cache-dir .
ENV PORT=8080 POLICY_DIR=/app/deploy/policies
USER app
EXPOSE 8080
CMD ["python", "-m", "toolgate"]
