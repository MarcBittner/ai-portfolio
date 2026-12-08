FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app

RUN pip install --no-cache-dir "mcp>=1.12,<2" "fastapi>=0.115" "uvicorn>=0.30" \
    "pydantic>=2.7" "jsonschema>=4"

COPY src/ /app/src/
ENV PYTHONPATH=/app/src \
    PORT=8080 \
    WAF_TRANSPORT=memory
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn waf.api:app --host 0.0.0.0 --port ${PORT}"]
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.environ['PORT'])"
