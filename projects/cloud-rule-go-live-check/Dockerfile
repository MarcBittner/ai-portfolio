FROM python:3.11-slim AS opa
COPY get-opa.sh /get-opa.sh
RUN sh /get-opa.sh /opa

FROM python:3.11-slim
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" && useradd --create-home --uid 1001 app
COPY --from=opa /opa/opa /usr/local/bin/opa
WORKDIR /app
COPY src/ src/
COPY policy/ policy/
COPY data/ data/
COPY services/ services/
COPY start.sh .
ENV PYTHONPATH=/app/src GOLIVE_ROOT=/app PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
